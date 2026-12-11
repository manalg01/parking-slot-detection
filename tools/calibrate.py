"""Calibrate the occupancy threshold on your own footage.

Logs every labelled slot's white-pixel ratio, splits them into known-empty and
known-occupied using ground_truth.csv, draws both histograms, and suggests the
threshold with the best accuracy (ties broken toward higher recall, because a
false "Free" sends a driver to a full slot).

Run:  backend/.venv/Scripts/python tools/calibrate.py [--apply] [--per-slot]
  --apply      write the suggested value into backend/config.py
  --per-slot   also print slots whose own best threshold differs a lot
Outputs data/calibration_histogram.png and data/ratios.csv.
"""
import argparse
import csv
import re
from collections import defaultdict

import cv2
import numpy as np

from _common import ROOT, config, iter_frames, load_ground_truth
from vision.detector import SlotDetector


def best_threshold(empty, occ):
    empty, occ = np.asarray(empty), np.asarray(occ)
    scored = []
    for t in np.arange(0.0, 0.8, 0.0025):
        tp, fn = (occ > t).sum(), (occ <= t).sum()
        tn, fp = (empty <= t).sum(), (empty > t).sum()
        acc = (tp + tn) / max(1, tp + tn + fp + fn)
        rec = tp / max(1, tp + fn)
        scored.append(((round(acc, 4), round(rec, 4)), float(t), acc, rec))
    top = max(k for k, *_ in scored)
    ties = [row for row in scored if row[0] == top]
    _, t, acc, rec = ties[len(ties) // 2]  # middle of the tied range = most margin both ways
    return t, acc, rec


def histogram_png(empty, occ, thr, path):
    """Plain-OpenCV histogram so no plotting library is needed."""
    Wd, Hd, pad = 900, 420, 50
    img = np.full((Hd, Wd, 3), 255, np.uint8)
    top = max(max(empty, default=0), max(occ, default=0), thr) * 1.1 or 1
    bins = 60
    he, _ = np.histogram(empty, bins=bins, range=(0, top))
    ho, _ = np.histogram(occ, bins=bins, range=(0, top))
    peak = max(he.max(initial=1), ho.max(initial=1))
    bw = (Wd - 2 * pad) / bins
    for i in range(bins):
        for h, col, off in ((he[i], (60, 160, 40), 0), (ho[i], (40, 40, 210), bw / 2)):
            x = int(pad + i * bw + off)
            y = int(Hd - pad - h / peak * (Hd - 2 * pad))
            cv2.rectangle(img, (x, y), (int(x + bw / 2) - 1, Hd - pad), col, -1)
    cv2.line(img, (pad, Hd - pad), (Wd - pad, Hd - pad), (0, 0, 0), 1)
    xt = int(pad + thr / top * (Wd - 2 * pad))
    cv2.line(img, (xt, pad - 10), (xt, Hd - pad), (0, 0, 0), 2)
    cv2.putText(img, f"threshold {thr:.3f}", (xt + 6, pad), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
    for k in range(6):
        v = top * k / 5
        x = int(pad + v / top * (Wd - 2 * pad))
        cv2.putText(img, f"{v:.2f}", (x - 14, Hd - pad + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 0), 1)
    cv2.putText(img, "white-pixel ratio per slot", (Wd // 2 - 100, Hd - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
    cv2.putText(img, f"empty (n={len(empty)})", (pad + 10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (60, 160, 40), 2)
    cv2.putText(img, f"occupied (n={len(occ)})", (pad + 220, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (40, 40, 210), 2)
    cv2.imwrite(str(path), img)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", default=config.VIDEO_SOURCE)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--per-slot", action="store_true")
    args = ap.parse_args()

    labels, conditions = load_ground_truth(config.GROUND_TRUTH_PATH)
    det = SlotDetector(config.SLOTS_PATH, threshold=config.THRESHOLD,
                       block=config.ADAPTIVE_BLOCK, c=config.ADAPTIVE_C, clahe=config.USE_CLAHE)
    empty, occ, rows = [], [], []
    per_slot = defaultdict(lambda: ([], []))
    by_cond = defaultdict(lambda: ([], []))
    for fr, frame in iter_frames(args.video, labels):
        for r in det.classify(frame):
            if r["id"] not in labels[fr]:
                continue
            truth = labels[fr][r["id"]]
            (occ if truth else empty).append(r["ratio"])
            per_slot[r["id"]][int(truth)].append(r["ratio"])
            by_cond[conditions[fr]][int(truth)].append(r["ratio"])
            rows.append([fr, r["id"], r["ratio"], int(truth), conditions[fr]])
    if not empty or not occ:
        raise SystemExit("Need labelled examples of both empty and occupied slots.")

    with open(ROOT / "data" / "ratios.csv", "w", newline="") as f:
        csv.writer(f).writerows([["frame", "slot_id", "ratio", "occupied", "condition"], *rows])

    thr, acc, rec = best_threshold(empty, occ)
    print(f"empty    ratios: n={len(empty):4d}  min={min(empty):.3f}  median={np.median(empty):.3f}  max={max(empty):.3f}")
    print(f"occupied ratios: n={len(occ):4d}  min={min(occ):.3f}  median={np.median(occ):.3f}  max={max(occ):.3f}")
    gap = min(occ) - max(empty)
    print(f"gap between humps: {gap:+.3f}  ({'clean separation' if gap > 0 else 'overlap: some errors unavoidable with one global value'})")
    print(f"\nSuggested THRESHOLD = {thr:.3f}   (accuracy {acc:.1%}, recall {rec:.1%} on labelled frames)")
    print(f"current   THRESHOLD = {config.THRESHOLD:.3f}")
    print("\nPer lighting condition (best value if tuned on that condition alone):")
    for cond, (e, o) in sorted(by_cond.items()):
        if e and o:
            t, a, r = best_threshold(e, o)
            print(f"  {cond:18s} thr={t:.3f}  acc={a:.1%}  (empty max {max(e):.3f}, occupied min {min(o):.3f})")

    if args.per_slot:
        print("\nSlots whose own best threshold differs from the global one by > 0.03:")
        for sid, (e, o) in sorted(per_slot.items()):
            if e and o:
                t, a, _ = best_threshold(e, o)
                if abs(t - thr) > 0.03:
                    print(f'  {sid}: "threshold": {t:.3f}   (acc {a:.1%})  -> add to that slot in slots.json')

    out = ROOT / "data" / "calibration_histogram.png"
    histogram_png(empty, occ, thr, out)
    print(f"\nHistogram: {out}\nRatios:    {ROOT / 'data' / 'ratios.csv'}")

    if args.apply:
        p = ROOT / "backend" / "config.py"
        s = p.read_text()
        s = re.sub(r'THRESHOLD = _env\("THRESHOLD", [0-9.]+, float\)',
                   f'THRESHOLD = _env("THRESHOLD", {thr:.3f}, float)', s)
        p.write_text(s)
        print(f"Wrote THRESHOLD = {thr:.3f} to backend/config.py")


if __name__ == "__main__":
    main()
