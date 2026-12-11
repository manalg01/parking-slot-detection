"""Draw slot polygons once on a still frame and save them to data/slots.json.

Run from backend/:   python -m vision.roi_picker [video_path] [frame_number]

  left-click   add a corner (4 corners = 1 slot)
  1..9         set the zone for the next slots (1 = "Row A", 2 = "Row B", ...)
  u            undo last slot (or the pending corners)
  s            save
  q            quit

Large frames are shown scaled down to fit the screen; saved points are always
in full-resolution video pixels.
"""
import json
import sys

import cv2
import numpy as np

import config

VIDEO = sys.argv[1] if len(sys.argv) > 1 else config.VIDEO_SOURCE
FRAME_NO = int(sys.argv[2]) if len(sys.argv) > 2 else 0
OUT = config.SLOTS_PATH
MAX_W, MAX_H = 1280, 720

cap = cv2.VideoCapture(VIDEO)
cap.set(cv2.CAP_PROP_POS_FRAMES, FRAME_NO)
ok, frame = cap.read()
cap.release()
if not ok:
    raise SystemExit(f"Could not read a frame from {VIDEO}")

h, w = frame.shape[:2]
scale = min(1.0, MAX_W / w, MAX_H / h)
slots, current = [], []
zone = "Row A"


def on_mouse(event, x, y, flags, param):
    if event == cv2.EVENT_LBUTTONDOWN:
        current.append([int(x / scale), int(y / scale)])
        if len(current) == 4:
            slots.append({"id": f"S{len(slots) + 1:02d}", "zone": zone,
                          "points": current.copy()})
            current.clear()


def to_view(p):
    return int(p[0] * scale), int(p[1] * scale)


cv2.namedWindow("pick")
cv2.setMouseCallback("pick", on_mouse)
print(__doc__)

while True:
    view = cv2.resize(frame, (int(w * scale), int(h * scale)))
    for s in slots:
        pts = np.array([to_view(p) for p in s["points"]], np.int32)
        cv2.polylines(view, [cv2.convexHull(pts)], True, (0, 255, 255), 2)
        cv2.putText(view, s["id"], to_view(s["points"][0]),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
    for p in current:
        cv2.circle(view, to_view(p), 4, (0, 0, 255), -1)
    cv2.putText(view, f"zone: {zone}   slots: {len(slots)}   [1-9 zone, u undo, s save, q quit]",
                (10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)
    cv2.imshow("pick", view)
    key = cv2.waitKey(20) & 0xFF
    if key == ord("u"):
        if current:
            current.clear()
        elif slots:
            slots.pop()
    elif ord("1") <= key <= ord("9"):
        zone = f"Row {chr(ord('A') + key - ord('1'))}"
    elif key == ord("s"):
        with open(OUT, "w") as f:
            json.dump({"frame_size": [w, h], "slots": slots}, f, indent=2)
        cv2.imwrite(str(config.DATA / "slots_overlay.png"), view)
        print(f"Saved {len(slots)} slots to {OUT} (screenshot: data/slots_overlay.png)")
    elif key == ord("q"):
        break
cv2.destroyAllWindows()
