"""Fake backend for building the dashboard before the vision engine is ready.

Serves the same /ws/slots, /api/status, /api/history and /api/metrics as the
real backend, with random slots flipping every second. No video or OpenCV needed.

Run:  backend/.venv/Scripts/python tools/fake_feed.py     (port 8000)
"""
import asyncio
import random
import time
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

SLOTS = [{"id": f"S{i + 1:02d}", "zone": "Row A" if i < 12 else "Row B",
          "occupied": random.random() < 0.6} for i in range(24)]
cars, history, clients = 0, [], set()


def payload(kind, ids=None):
    occ = sum(s["occupied"] for s in SLOTS)
    minutes = cars * 4.0
    fuel = minutes / 60 * 0.6
    return {"type": kind, "ts": time.time(),
            "slots": [s for s in SLOTS if ids is None or s["id"] in ids],
            "summary": {"total": len(SLOTS), "free": len(SLOTS) - occ, "occupied": occ},
            "emissions": {"cars_guided": cars, "idle_min_saved": round(minutes, 1),
                          "fuel_l_saved": round(fuel, 2), "co2_kg_saved": round(fuel * 2.31, 2)}}


async def flipper():
    global cars
    while True:
        await asyncio.sleep(1)
        s = random.choice(SLOTS)
        s["occupied"] = not s["occupied"]
        cars += s["occupied"]
        history.append({"t": time.time(), "occupied": sum(x["occupied"] for x in SLOTS), "total": len(SLOTS)})
        for ws in list(clients):
            try:
                await ws.send_json(payload("update", {s["id"]}))
            except Exception:
                clients.discard(ws)


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(flipper())
    yield
    task.cancel()


app = FastAPI(title="ParkSmart fake feed", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.websocket("/ws/slots")
async def ws_slots(ws: WebSocket):
    await ws.accept()
    clients.add(ws)
    try:
        await ws.send_json(payload("snapshot"))
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)


@app.get("/api/status")
def status():
    return payload("snapshot")


@app.get("/api/history")
def get_history():
    return history[-500:]


@app.get("/api/metrics")
def metrics():
    return {"processing": {"count": 0, "avg_ms": None, "p95_ms": None},
            "end_to_end": {"count": 0, "avg_ms": None, "p95_ms": None}, "fake": True}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
