"""Processing-time benchmark and the 50+-slot scaling test.

Times detector.classify with time.perf_counter() on real frames, first with the
lot's own slots, then with the polygons duplicated to 48, 96 and 192 slots to
back the "scalable to hundreds of slots" claim.

Run:  backend/.venv/Scripts/python tools/benchmark.py [--frames 200]
Writes data/results_latency.md.
"""
import argparse
import json
import statistics
import tempfile
import time

import cv2

from _common import ROOT, config
from vision.detector import SlotDetector


def load_frames(video, n):
    cap = cv2.VideoCapture(str(video))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or n
    step = max(1, total // n)
    frames, i = [], 0
    while len(frames) < n:
        ok = cap.grab()
        if not ok:
            break
        if i % step == 0:
            frames.append(cap.retrieve()[1])
        i += 1
    cap.release()
    return frames


def time_detector(slots_path, frames):
    det = SlotDetector(slots_path, threshold=config.THRESHOLD,
                       block=config.ADAPTIVE_BLOCK, c=config.ADAPTIVE_C, clahe=config.USE_CLAHE)
    det.classify(frames[0])  # build masks once
    ms = []
    for f in frames:
        t0 = time.perf_counter()
        det.classify(f)
        ms.append((time.perf_counter() - t0) * 1000)
    ms.sort()
    return len(det.slots), statistics.fmean(ms), ms[int(0.95 * (len(ms) - 1))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", type=int, default=200)
    ap.add_argument("--video", default=config.VIDEO_SOURCE)
    args = ap.parse_args()
    frames = load_frames(args.video, args.frames)
    h, w = frames[0].shape[:2]
    base = json.load(open(config.SLOTS_PATH))

    rows = [time_detector(config.SLOTS_PATH, frames)]
    for factor in (2, 4, 8):
        slots = [{**s, "id": f"{s['id']}x{k}"} for k in range(factor) for s in base["slots"]]
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
            json.dump({**base, "slots": slots}, tf)
        rows.append(time_detector(tf.name, frames))

    lines = [f"Processing time per frame, {len(frames)} frames at {w}x{h}, measured with time.perf_counter().",
             f"Debounce adds {config.DEBOUNCE_FRAMES} frames / {config.PROCESS_FPS:g} fps = "
             f"{config.DEBOUNCE_FRAMES / config.PROCESS_FPS * 1000:.0f} ms before a change is accepted.", "",
             "| Slots | Avg (ms) | 95th pct (ms) | Max fps |", "|---|---|---|---|"]
    for n, avg, p95 in rows:
        lines.append(f"| {n} | {avg:.2f} | {p95:.2f} | {1000 / avg:.0f} |")
    text = "\n".join(lines)
    print(text)
    (ROOT / "data" / "results_latency.md").write_text(text + "\n")
    print(f"\nSaved to {ROOT / 'data' / 'results_latency.md'}")


if __name__ == "__main__":
    main()
