"""ParkSmart backend: FastAPI + WebSocket.

One background task reads frames, runs the detector and debouncer, and pushes
only the slots that changed to every connected browser. New browsers get a full
snapshot first, so they never start blank.

Run from backend/:   uvicorn main:app --reload --port 8000
"""
import asyncio
import json
import logging
import statistics
import threading
import time
from collections import deque
from contextlib import asynccontextmanager

import cv2
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

import config
from emissions import EmissionsEngine
from vision.detector import SlotDetector
from vision.smoothing import Debouncer

log = logging.getLogger("parksmart")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

detector = SlotDetector(config.SLOTS_PATH, threshold=config.THRESHOLD,
                        block=config.ADAPTIVE_BLOCK, c=config.ADAPTIVE_C, clahe=config.USE_CLAHE)
debounce = Debouncer(n=config.DEBOUNCE_FRAMES)
engine = EmissionsEngine(config.T_BASELINE_MIN, config.T_GUIDED_MIN,
                         config.BURN_L_PER_H, config.EF_PETROL)
clients: set[WebSocket] = set()
history: deque = deque(maxlen=config.HISTORY_MAX_POINTS)  # occupancy over time, for the chart
proc_ms: deque = deque(maxlen=2000)   # detector.classify time per frame
e2e_ms: deque = deque(maxlen=2000)    # browser-reported push latency
stats = {"frames": 0, "started": time.time(), "last_error": None, "source_ok": False}


# ---------------------------------------------------------------- frame source
class FrameSource:
    """MP4 files: skip frames so the video plays in real time at PROCESS_FPS, loop at the end.
    Live streams (rtsp/http/camera index): a reader thread keeps only the newest frame,
    so OpenCV's buffer never builds up seconds of lag."""

    def __init__(self, source):
        self.source = source
        self.live = not str(source).lower().endswith((".mp4", ".avi", ".mov", ".mkv"))
        src = int(source) if str(source).isdigit() else source
        self.cap = cv2.VideoCapture(src)
        if not self.cap.isOpened():
            raise RuntimeError(f"Cannot open video source {source!r}")
        if self.live:
            self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            self._latest, self._lock, self._stop = None, threading.Lock(), False
            threading.Thread(target=self._reader, daemon=True).start()
        else:
            fps = self.cap.get(cv2.CAP_PROP_FPS) or 25
            self.stride = max(1, round(fps / config.PROCESS_FPS))

    def _reader(self):
        while not self._stop:
            ok, frame = self.cap.read()
            if ok:
                with self._lock:
                    self._latest = frame
            else:
                time.sleep(0.05)

    def read(self):
        if self.live:
            with self._lock:
                frame, self._latest = self._latest, None
            return frame
        for _ in range(self.stride - 1):
            if not self.cap.grab():
                break
        ok, frame = self.cap.read()
        if not ok:  # loop the demo video
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, frame = self.cap.read()
        return frame if ok else None

    def close(self):
        if self.live:
            self._stop = True
        self.cap.release()


# ---------------------------------------------------------------- messages
def payload(kind, ids=None):
    slots = [{"id": s["id"], "zone": s.get("zone"),
              "occupied": bool(debounce.state.get(s["id"], False))}
             for s in detector.slots if ids is None or s["id"] in ids]
    occ = sum(bool(v) for v in debounce.state.values())
    total = len(detector.slots)
    return {"type": kind, "ts": time.time(), "slots": slots,
            "summary": {"total": total, "free": total - occ, "occupied": occ},
            "emissions": engine.totals()}


async def broadcast(msg):
    dead = []
    for ws in list(clients):  # copy: the set can change while we await
        try:
            await ws.send_json(msg)
        except Exception:
            dead.append(ws)
    for ws in dead:
        clients.discard(ws)


def record_history():
    history.append({"t": round(time.time(), 1),
                    "occupied": sum(bool(v) for v in debounce.state.values()),
                    "total": len(detector.slots)})


# ---------------------------------------------------------------- vision loop
async def vision_loop():
    src, primed, last_hist = None, False, 0.0
    period = 1 / config.PROCESS_FPS
    while True:
        tick = time.perf_counter()
        try:
            if src is None:
                src = await asyncio.to_thread(FrameSource, config.VIDEO_SOURCE)
                stats["source_ok"] = True
                log.info("Video source opened: %s", config.VIDEO_SOURCE)
            frame = await asyncio.to_thread(src.read)
            if frame is not None:
                t0 = time.perf_counter()
                raw = await asyncio.to_thread(detector.classify, frame)
                proc_ms.append((time.perf_counter() - t0) * 1000)
                stats["frames"] += 1
                changed = debounce.update(raw)
                if primed:
                    parks = sum(1 for sid in changed if debounce.state[sid])  # a car just parked
                    if parks:
                        engine.record_park(parks)
                primed = True  # the first frame only sets the starting state
                if changed:
                    await broadcast(payload("update", set(changed)))
                if time.time() - last_hist >= config.HISTORY_INTERVAL_S:
                    record_history()
                    last_hist = time.time()
        except asyncio.CancelledError:
            raise
        except Exception as e:  # keep the server alive; retry the source
            stats["last_error"], stats["source_ok"] = repr(e), False
            log.exception("Vision loop error; retrying in 2 s")
            if src is not None:
                src.close()
                src = None
            await asyncio.sleep(2)
            continue
        await asyncio.sleep(max(0.0, period - (time.perf_counter() - tick)))


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(vision_loop())
    yield
    task.cancel()


app = FastAPI(title="ParkSmart API", lifespan=lifespan,
              description="Live parking-slot occupancy and emissions-saved estimates.")
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS,
                   allow_methods=["*"], allow_headers=["*"])


@app.websocket("/ws/slots")
async def ws_slots(ws: WebSocket):
    await ws.accept()
    clients.add(ws)
    try:
        await ws.send_json(payload("snapshot"))
        while True:
            text = await ws.receive_text()  # also keeps the socket open
            try:
                msg = json.loads(text)
                if msg.get("type") == "latency" and 0 <= float(msg["ms"]) < 60000:
                    e2e_ms.append(float(msg["ms"]))
            except (ValueError, KeyError, TypeError, AttributeError):
                pass
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)


@app.get("/api/status", summary="Full snapshot of every slot, counters and emissions")
def status():
    return payload("snapshot")


@app.get("/api/history", summary="Occupancy over time (last 24 h)")
def get_history():
    return list(history)


def _summary(values):
    v = sorted(values)
    if not v:
        return {"count": 0, "avg_ms": None, "p95_ms": None}
    return {"count": len(v), "avg_ms": round(statistics.fmean(v), 2),
            "p95_ms": round(v[min(len(v) - 1, int(0.95 * len(v)))], 2)}


@app.get("/api/config", summary="Model constants shown on the dashboard")
def get_config():
    return {"t_baseline_min": config.T_BASELINE_MIN, "t_guided_min": config.T_GUIDED_MIN,
            "burn_l_per_h": config.BURN_L_PER_H,
            "ef_kg_per_l": {"petrol": config.EF_PETROL, "diesel": config.EF_DIESEL},
            "debounce_frames": config.DEBOUNCE_FRAMES, "process_fps": config.PROCESS_FPS,
            "threshold": config.THRESHOLD, "slots": len(detector.slots)}


@app.get("/api/metrics", summary="Processing time and end-to-end push latency")
def metrics():
    return {"processing": _summary(proc_ms), "end_to_end": _summary(e2e_ms),
            "frames_processed": stats["frames"], "clients": len(clients),
            "uptime_s": round(time.time() - stats["started"]),
            "source_ok": stats["source_ok"], "last_error": stats["last_error"],
            "debounce_delay_ms": round(config.DEBOUNCE_FRAMES / config.PROCESS_FPS * 1000)}
