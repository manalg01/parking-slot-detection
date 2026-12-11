import json

import cv2
import numpy as np

from vision.detector import SlotDetector


def make_scene(tmp_path):
    rng = np.random.default_rng(0)
    img = np.clip(rng.normal(95, 3, (300, 400)), 0, 255).astype(np.uint8)
    img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    # "car" in the left slot: body, windows, wheels -> many edges
    cv2.rectangle(img, (40, 40), (140, 260), (210, 210, 210), -1)
    for y in (70, 190):  # windows
        cv2.rectangle(img, (50, y), (130, y + 30), (30, 30, 30), -1)
    for x, y in ((34, 60), (134, 60), (34, 210), (134, 210)):  # wheels
        cv2.rectangle(img, (x, y), (x + 12, y + 30), (15, 15, 15), -1)
    for x in (60, 90, 120):  # panel lines
        cv2.line(img, (x, 110), (x, 180), (60, 60, 60), 2)
    slots = {"frame_size": [400, 300], "slots": [
        {"id": "S01", "points": [[30, 30], [150, 30], [150, 270], [30, 270]]},
        {"id": "S02", "points": [[230, 30], [350, 30], [350, 270], [230, 270]]},
    ]}
    p = tmp_path / "slots.json"
    p.write_text(json.dumps(slots))
    return img, p


def test_car_slot_has_higher_ratio_than_empty(tmp_path):
    img, p = make_scene(tmp_path)
    det = SlotDetector(p, threshold=0.03)
    res = {r["id"]: r for r in det.classify(img)}
    assert res["S01"]["ratio"] > res["S02"]["ratio"]
    assert res["S01"]["occupied"] and not res["S02"]["occupied"]


def test_per_slot_threshold_and_resize(tmp_path):
    img, p = make_scene(tmp_path)
    cfg = json.loads(p.read_text())
    cfg["slots"][0]["threshold"] = 0.99  # override: never occupied
    p.write_text(json.dumps(cfg))
    det = SlotDetector(p, threshold=0.03)
    assert not det.classify(img)[0]["occupied"]
    big = cv2.resize(img, (800, 600))  # polygons scale with the frame
    det2 = SlotDetector(p, threshold=0.03)
    assert det2._scaled_points(det2.slots[1], big.shape)[0].tolist() == [460, 60]
    assert len(det2.classify(big)) == 2
