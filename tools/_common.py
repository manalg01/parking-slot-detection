"""Shared helpers for the tools/ scripts (puts backend/ on the import path)."""
import csv
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import cv2  # noqa: E402

import config  # noqa: E402,F401


def load_ground_truth(path):
    """-> {frame: {slot_id: occupied}}, {frame: condition}"""
    labels, conditions = defaultdict(dict), {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            fr = int(row["frame"])
            labels[fr][row["slot_id"]] = row["occupied"].strip() in ("1", "true", "True", "yes")
            conditions[fr] = (row.get("condition") or "all").strip() or "all"
    return dict(labels), conditions


def iter_frames(video, wanted):
    """Read the video sequentially (seeking is unreliable for some codecs) and
    yield (frame_number, frame) for each frame number in `wanted`."""
    wanted = set(wanted)
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise SystemExit(f"Cannot open {video}")
    n, last = 0, max(wanted) if wanted else -1
    while n <= last:
        ok = cap.grab()
        if not ok:
            break
        if n in wanted:
            ok, frame = cap.retrieve()
            if ok:
                yield n, frame
        n += 1
    cap.release()
