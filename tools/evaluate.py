"""Accuracy test: compare the detector with hand labels in ground_truth.csv.

"Occupied" is the positive class. A false "Free" (FN) sends a driver to a full
slot, so recall matters more than precision.

Run:  backend/.venv/Scripts/python tools/evaluate.py
Prints the results table and writes it to data/results_accuracy.md.
"""
import argparse
from collections import defaultdict

from _common import ROOT, config, iter_frames, load_ground_truth
from vision.detector import SlotDetector

NAMES = {"bright_shadows": "Bright sun, shadows", "overcast_evening": "Overcast / evening",
         "busy": "Busy, cars moving"}


def metrics(c):
    tp, tn, fp, fn = c["tp"], c["tn"], c["fp"], c["fn"]
    n = tp + tn + fp + fn
    acc = (tp + tn) / n if n else 0
    prec = tp / (tp + fp) if tp + fp else 0
    rec = tp / (tp + fn) if tp + fn else 0
    return n, acc, prec, rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", default=config.VIDEO_SOURCE)
    ap.add_argument("--threshold", type=float, default=config.THRESHOLD)
    args = ap.parse_args()

    labels, conditions = load_ground_truth(config.GROUND_TRUTH_PATH)
    det = SlotDetector(config.SLOTS_PATH, threshold=args.threshold,
                       block=config.ADAPTIVE_BLOCK, c=config.ADAPTIVE_C, clahe=config.USE_CLAHE)
    counts = defaultdict(lambda: defaultdict(int))
    frames = defaultdict(set)
    errors = []
    for fr, frame in iter_frames(args.video, labels):
        cond = conditions[fr]
        for r in det.classify(frame):
            if r["id"] not in labels[fr]:
                continue
            truth, pred = labels[fr][r["id"]], r["occupied"]
            key = ("tp" if pred else "fn") if truth else ("fp" if pred else "tn")
            for group in (cond, "overall"):
                counts[group][key] += 1
                frames[group].add(fr)
            if pred != truth:
                errors.append((fr, r["id"], r["ratio"], "missed car (FN)" if truth else "false occupied (FP)", cond))

    order = [c for c in NAMES if c in counts] + sorted(c for c in counts if c not in NAMES and c != "overall") + ["overall"]
    lines = [f"Threshold {args.threshold:.3f}, adaptive block {config.ADAPTIVE_BLOCK}, C {config.ADAPTIVE_C}; raw single-frame decisions (no debounce).", "",
             "| Condition | Frames | Slot decisions | Accuracy | Precision | Recall |",
             "|---|---|---|---|---|---|"]
    for c in order:
        n, acc, prec, rec = metrics(counts[c])
        name = "**Overall**" if c == "overall" else NAMES.get(c, c)
        lines.append(f"| {name} | {len(frames[c])} | {n} | {acc:.1%} | {prec:.1%} | {rec:.1%} |")
    o = counts["overall"]
    lines += ["", f"Confusion (overall): TP={o['tp']} TN={o['tn']} FP={o['fp']} FN={o['fn']}"]
    if errors:
        lines += ["", "Errors (frame, slot, ratio, type, condition):"]
        lines += [f"- {fr}, {sid}, {ratio:.3f}, {kind}, {cond}" for fr, sid, ratio, kind, cond in errors[:40]]
        if len(errors) > 40:
            lines.append(f"- ... {len(errors) - 40} more")
    text = "\n".join(lines)
    print(text)
    (ROOT / "data" / "results_accuracy.md").write_text(text + "\n")
    print(f"\nSaved to {ROOT / 'data' / 'results_accuracy.md'}")


if __name__ == "__main__":
    main()
