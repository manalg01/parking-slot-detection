"""Quick visual check: draws each slot green/red with its ratio on the video.

Run from backend/:   python -m vision.preview [video_path]
Keys: q quit, space pause, + / - nudge the global threshold live.
"""
import sys

import cv2
import numpy as np

import config
from vision.detector import SlotDetector
from vision.smoothing import Debouncer

source = sys.argv[1] if len(sys.argv) > 1 else config.VIDEO_SOURCE
det = SlotDetector(config.SLOTS_PATH, threshold=config.THRESHOLD,
                   block=config.ADAPTIVE_BLOCK, c=config.ADAPTIVE_C, clahe=config.USE_CLAHE)
deb = Debouncer(n=config.DEBOUNCE_FRAMES)
cap = cv2.VideoCapture(source)
fps = cap.get(cv2.CAP_PROP_FPS) or 25
stride = max(1, round(fps / config.PROCESS_FPS))
delay = max(1, int(1000 / config.PROCESS_FPS))
paused = False

while True:
    if not paused:
        for _ in range(stride - 1):
            cap.grab()
        ok, frame = cap.read()
        if not ok:
            break
        raw = det.classify(frame)
        deb.update(raw)
        for s, r in zip(det.slots, raw):
            occ = deb.state.get(s["id"], False)
            color = (0, 0, 255) if occ else (0, 200, 0)
            pts = det._scaled_points(s, frame.shape)
            cv2.polylines(frame, [pts], True, color, 2)
            cv2.putText(frame, f'{s["id"]} {r["ratio"]:.2f}', tuple(int(v) for v in pts[0]),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)
        free = sum(not v for v in deb.state.values())
        cv2.putText(frame, f"Free: {free}/{len(det.slots)}   thr={det.threshold:.3f}", (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        cv2.imshow("ParkSmart preview", frame)
    key = cv2.waitKey(delay) & 0xFF
    if key == ord("q"):
        break
    if key == ord(" "):
        paused = not paused
    elif key in (ord("+"), ord("=")):
        det.threshold += 0.01
    elif key == ord("-"):
        det.threshold = max(0.0, det.threshold - 0.01)
cap.release()
cv2.destroyAllWindows()
