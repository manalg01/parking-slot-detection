"""Generate a SYNTHETIC parking-lot clip for development and demos.

Writes, in data/:
  videos/lot.mp4          6-minute 960x540 clip seen from an elevated camera (perspective)
  slots.json              4-point polygons for the 24 slots, matching the clip
  ground_truth.csv        exact labels every 10 s (frame, slot_id, occupied, condition, t)

The clip includes cars parking and leaving, through traffic in the aisle,
people walking across empty slots, a static tree shadow, sweeping cloud shadows,
an overcast period and an evening fade-out, so every robustness check in the
project guide can be exercised before real footage exists.

This is NOT a substitute for your own footage in the report: replace it with a
real clip, redraw slots with vision/roi_picker.py, and hand-label frames.

Run:  backend/.venv/Scripts/python tools/make_demo_video.py [--minutes 6] [--seed 7]
"""
import argparse
import csv
import json
import math
import random
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

W, H, FPS = 1280, 720, 15       # world/render size
OUT_SCALE = 0.75                # written video is 960x540
COLS = 12
SLOT_W, SLOT_H = 96, 200
X0 = (W - COLS * SLOT_W) // 2
ROW_A_Y, ROW_B_Y = 70, 450          # top of each row in world coords
AISLE_Y = (ROW_A_Y + SLOT_H + ROW_B_Y) // 2
CAR_L, CAR_W = 150, 64
INSET = 9                           # polygons sit slightly inside the painted lines
MOVE_S = 3.0                        # seconds for a car to pull in / out
TARMAC = 92

PALETTE = [  # BGR
    (235, 235, 235), (200, 200, 205), (150, 150, 155), (40, 40, 44), (28, 28, 30),
    (40, 40, 180), (160, 80, 30), (60, 110, 40), (30, 140, 200), (120, 60, 90),
]

# camera: world rectangle -> trapezoid (elevated view, far side at the top)
SRC = np.float32([[0, 0], [W, 0], [W, H], [0, H]])
DST = np.float32([[150, 40], [W - 150, 40], [W + 30, H + 10], [-30, H + 10]])
HOMO = cv2.getPerspectiveTransform(SRC, DST)
OW, OH = int(W * OUT_SCALE), int(H * OUT_SCALE)
HOMO_OUT = cv2.getPerspectiveTransform(SRC, DST * OUT_SCALE)


def warp_pts(pts):
    p = cv2.perspectiveTransform(np.float32(pts).reshape(-1, 1, 2), HOMO)
    return [[int(round(x * OUT_SCALE)), int(round(y * OUT_SCALE))] for x, y in p.reshape(-1, 2)]


def slot_rect(i):
    row, col = divmod(i, COLS)
    x = X0 + col * SLOT_W
    y = ROW_A_Y if row == 0 else ROW_B_Y
    return x, y, row


# ---------------------------------------------------------------- drawing
def shade(c, f):
    return tuple(int(max(0, min(255, v * f))) for v in c)


def rrect(img, x1, y1, x2, y2, r, color):
    x1, y1, x2, y2, r = map(int, (x1, y1, x2, y2, r))
    cv2.rectangle(img, (x1 + r, y1), (x2 - r, y2), color, -1)
    cv2.rectangle(img, (x1, y1 + r), (x2, y2 - r), color, -1)
    for cx, cy in ((x1 + r, y1 + r), (x2 - r, y1 + r), (x1 + r, y2 - r), (x2 - r, y2 - r)):
        cv2.circle(img, (cx, cy), r, color, -1, cv2.LINE_AA)


_SPRITES = {}


def draw_car(img, cx, cy, color, up=True, horizontal=False):
    """Top-down car centred at (cx, cy). Drawn vertically, rotated if horizontal."""
    key = (color, up, horizontal)
    if key not in _SPRITES:
        _SPRITES[key] = render_car(color, up, horizontal)
    tile, alpha = _SPRITES[key]
    paste(img, tile, alpha, cx, cy, shadow=True)


def render_car(color, up, horizontal):
    pad = 12
    tile = np.zeros((CAR_L + 2 * pad, CAR_W + 2 * pad, 3), np.uint8)
    alpha = np.zeros(tile.shape[:2], np.uint8)
    L, Wd = CAR_L, CAR_W
    ox, oy = pad, pad
    dark = (34, 36, 42)
    for wx in (ox - 4, ox + Wd - 8):  # wheels
        for wy in (oy + 22, oy + L - 48):
            cv2.rectangle(tile, (wx, wy), (wx + 12, wy + 26), (18, 18, 18), -1)
            cv2.rectangle(alpha, (wx, wy), (wx + 12, wy + 26), 255, -1)
    rrect(tile, ox, oy, ox + Wd, oy + L, 14, color)
    rrect(alpha, ox, oy, ox + Wd, oy + L, 14, 255)
    cv2.rectangle(tile, (ox + 2, oy + 2), (ox + Wd - 2, oy + L - 2), shade(color, 0.7), 2, cv2.LINE_AA)
    for lx in (ox + 18, ox + Wd - 18):  # hood creases
        cv2.line(tile, (lx, oy + 8), (lx, oy + 38), shade(color, 0.75), 1, cv2.LINE_AA)
    ws = np.int32([[ox + 7, oy + 66], [ox + Wd - 7, oy + 66], [ox + Wd - 11, oy + 42], [ox + 11, oy + 42]])
    cv2.fillPoly(tile, [ws], dark, cv2.LINE_AA)
    cv2.rectangle(tile, (ox + 10, oy + 68), (ox + Wd - 10, oy + 112), shade(color, 0.9), -1)
    cv2.line(tile, (ox + 10, oy + 90), (ox + Wd - 10, oy + 90), shade(color, 0.7), 1)
    rw = np.int32([[ox + 9, oy + 114], [ox + Wd - 9, oy + 114], [ox + Wd - 12, oy + 132], [ox + 12, oy + 132]])
    cv2.fillPoly(tile, [rw], dark, cv2.LINE_AA)
    for sx in (ox - 6, ox + Wd):  # mirrors
        cv2.rectangle(tile, (sx, oy + 50), (sx + 6, oy + 58), shade(color, 0.6), -1)
        cv2.rectangle(alpha, (sx, oy + 50), (sx + 6, oy + 58), 255, -1)
    for hx in (ox + 6, ox + Wd - 18):
        cv2.rectangle(tile, (hx, oy + 3), (hx + 12, oy + 8), (190, 240, 250), -1)
        cv2.rectangle(tile, (hx, oy + L - 8), (hx + 12, oy + L - 3), (30, 30, 200), -1)
    if not up:
        tile, alpha = cv2.rotate(tile, cv2.ROTATE_180), cv2.rotate(alpha, cv2.ROTATE_180)
    if horizontal:
        tile = cv2.rotate(tile, cv2.ROTATE_90_CLOCKWISE)
        alpha = cv2.rotate(alpha, cv2.ROTATE_90_CLOCKWISE)
    return tile, alpha


def draw_person(img, cx, cy, shirt):
    tile = np.zeros((40, 30, 3), np.uint8)
    alpha = np.zeros((40, 30), np.uint8)
    cv2.ellipse(tile, (15, 22), (12, 7), 0, 0, 360, shirt, -1, cv2.LINE_AA)
    cv2.ellipse(alpha, (15, 22), (12, 7), 0, 0, 360, 255, -1)
    cv2.circle(tile, (15, 21), 6, (40, 50, 70), -1, cv2.LINE_AA)
    cv2.circle(alpha, (15, 21), 6, 255, -1)
    paste(img, tile, alpha, cx, cy, shadow=True)


def paste(img, tile, alpha, cx, cy, shadow=False):
    th, tw = alpha.shape
    x1, y1 = int(cx - tw / 2), int(cy - th / 2)
    for dx, dy, kind in ((7, 7, "shadow"), (0, 0, "obj")) if shadow else ((0, 0, "obj"),):
        ax1, ay1 = max(0, x1 + dx), max(0, y1 + dy)
        ax2, ay2 = min(img.shape[1], x1 + dx + tw), min(img.shape[0], y1 + dy + th)
        if ax1 >= ax2 or ay1 >= ay2:
            continue
        a = alpha[ay1 - y1 - dy:ay2 - y1 - dy, ax1 - x1 - dx:ax2 - x1 - dx]
        roi = img[ay1:ay2, ax1:ax2]
        m = (a > 0)[..., None]
        if kind == "shadow":
            roi[:] = np.where(m, roi // 2 + roi // 16, roi)
        else:
            roi[:] = np.where(m, tile[ay1 - y1 - dy:ay2 - y1 - dy, ax1 - x1 - dx:ax2 - x1 - dx], roi)


def make_background(rng):
    tex = rng.normal(0, 1, (H, W)).astype(np.float32)
    tex = cv2.GaussianBlur(tex, (0, 0), 1.6) * 9 + cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 25) * 30
    img = np.clip(TARMAC + tex, 0, 255).astype(np.uint8)
    img = cv2.merge([img, img, np.clip(img.astype(np.int16) + 3, 0, 255).astype(np.uint8)])
    grass = (60, 120, 70)
    img[:ROW_A_Y - 18] = grass
    img[ROW_B_Y + SLOT_H + 18:] = grass
    line = (215, 218, 220)
    for top in (ROW_A_Y, ROW_B_Y):
        for c in range(COLS + 1):
            x = X0 + c * SLOT_W
            cv2.line(img, (x, top), (x, top + SLOT_H), line, 4, cv2.LINE_AA)
        edge = top if top == ROW_A_Y else top + SLOT_H
        cv2.line(img, (X0, edge), (X0 + COLS * SLOT_W, edge), line, 4, cv2.LINE_AA)
    for x in range(40, W, 90):  # dashed aisle centre line
        cv2.line(img, (x, AISLE_Y), (x + 45, AISLE_Y), (60, 200, 230), 3)
    cv2.putText(img, "ENTRY", (12, AISLE_Y - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.8, line, 2, cv2.LINE_AA)
    return img


# ---------------------------------------------------------------- scenario
def build_scenario(duration, rng_py):
    n = 2 * COLS
    occupied0 = [rng_py.random() < 0.55 for _ in range(n)]
    colors = [rng_py.choice(PALETTE) for _ in range(n)]
    events = [[] for _ in range(n)]          # per slot: (t_start, arriving, color)
    busy_until = [0.0] * n
    t = 4.0
    while t < duration - 6:
        t += rng_py.expovariate(1 / 5.5)
        if t >= duration - 6:
            break
        cand = [i for i in range(n) if busy_until[i] < t - 8]
        if not cand:
            continue
        i = rng_py.choice(cand)
        occ_now = occupied0[i] if not events[i] else events[i][-1][1]
        col = rng_py.choice(PALETTE)
        events[i].append((t, not occ_now, col if not occ_now else None))
        busy_until[i] = t + MOVE_S
    traffic = [(rng_py.uniform(0, duration - 15), rng_py.choice(PALETTE), rng_py.random() < 0.5)
               for _ in range(int(duration / 20))]
    walkers = [(rng_py.uniform(0, duration - 25), rng_py.randrange(2), rng_py.random() < 0.5,
                rng_py.choice([(200, 60, 40), (40, 160, 220), (230, 230, 230), (50, 50, 160)]))
               for _ in range(int(duration / 14))]
    clouds = [rng_py.uniform(10, duration - 40) for _ in range(int(duration / 45))]
    return occupied0, colors, events, traffic, walkers, clouds


def slot_state(i, t, occupied0, colors, events):
    """Return (offset_px, color, up) of the car in slot i at time t, or None if empty.
    offset 0 = parked; offset > 0 = still in the aisle."""
    occ, color = occupied0[i], colors[i]
    for (te, arriving, col) in events[i]:
        if t < te:
            break
        if t < te + MOVE_S:  # moving
            p = (t - te) / MOVE_S
            ease = 1 - (1 - p) ** 2 if arriving else p ** 2
            frac = (1 - ease) if arriving else ease
            if arriving:
                color = col
            return frac * (SLOT_H + 30), color
        occ = arriving
        if arriving:
            color = col
    return (0.0, color) if occ else None


def brightness(t, duration):
    a, b = 0.42 * duration, 0.66 * duration
    if t < a:
        return 1.0
    if t < b:
        return 1.0 - 0.25 * min(1, (t - a) / 15)
    return 0.75 - 0.27 * min(1, (t - b) / (duration - b))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=6)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--labels-only", action="store_true",
                    help="rewrite slots.json and ground_truth.csv without re-rendering the video")
    args = ap.parse_args()
    duration = args.minutes * 60
    rng = np.random.default_rng(args.seed)
    rng_py = random.Random(args.seed)
    (DATA / "videos").mkdir(parents=True, exist_ok=True)

    base = make_background(rng)
    occupied0, colors, events, traffic, walkers, clouds = build_scenario(duration, rng_py)

    # slots.json from the same geometry, warped into camera view
    slots = []
    for i in range(2 * COLS):
        x, y, row = slot_rect(i)
        quad = [[x + INSET, y + INSET], [x + SLOT_W - INSET, y + INSET],
                [x + SLOT_W - INSET, y + SLOT_H - INSET], [x + INSET, y + SLOT_H - INSET]]
        slots.append({"id": f"S{i + 1:02d}", "zone": "Row A" if row == 0 else "Row B",
                      "points": warp_pts(quad)})
    with open(DATA / "slots.json", "w") as f:
        json.dump({"frame_size": [OW, OH], "slots": slots}, f, indent=2)

    # static lighting: tree shadow over S05/S06 (row A) with dappled holes
    tree = np.ones((H, W), np.float32)
    tx, ty = X0 + 4 * SLOT_W + 96, ROW_A_Y + 120
    blob = np.zeros((H, W), np.float32)
    cv2.ellipse(blob, (tx, ty), (130, 110), 15, 0, 360, 1.0, -1)
    holes = (rng.random((H, W)) > 0.985).astype(np.float32)
    blob = np.clip(blob - cv2.dilate(holes, np.ones((7, 7))) * 0.6, 0, 1)
    tree -= cv2.GaussianBlur(blob, (0, 0), 6) * 0.5
    LS = 8  # lighting is smooth, so compute it at 1/8 resolution
    tree_s = cv2.resize(tree, (W // LS, H // LS), interpolation=cv2.INTER_AREA)
    yy, xx = np.mgrid[0:H // LS, 0:W // LS].astype(np.float32) * LS
    noise_bank = [rng.normal(0, 2.0, (OH, OW, 3)).astype(np.float32) for _ in range(16)]

    out = None if args.labels_only else cv2.VideoWriter(
        str(DATA / "videos" / "lot.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (OW, OH))
    gt_rows = []
    n_frames = int(duration * FPS)
    gt_times = set(int((10 * k + 5) * FPS) for k in range(int(duration // 10)))
    for f in range(n_frames):
        if args.labels_only and f not in gt_times:
            continue
        t = f / FPS
        world = base.copy()
        parking = False  # a car pulling into / out of a slot
        for (t0, col, ltr) in traffic:  # through traffic along the aisle
            if t0 <= t < t0 + 9:
                p = (t - t0) / 9
                x = -100 + p * (W + 200) if ltr else W + 100 - p * (W + 200)
                draw_car(world, x, AISLE_Y + (35 if ltr else -35), col, up=ltr, horizontal=True)
        truth = []
        for i in range(2 * COLS):
            x, y, row = slot_rect(i)
            st = slot_state(i, t, occupied0, colors, events)
            occ = False
            if st is not None:
                off, col = st
                cy = y + SLOT_H / 2 + (off if row == 0 else -off)
                draw_car(world, x + SLOT_W / 2, cy, col, up=(row == 1))
                occ = off < CAR_L / 2  # more than half the car inside the slot
                parking |= off > 0
            truth.append(occ)
        for (t0, row, ltr, shirt) in walkers:  # people crossing a row of slots
            if t0 <= t < t0 + 22:
                p = (t - t0) / 22
                x = X0 - 30 + p * (COLS * SLOT_W + 60)
                x = x if ltr else W - x
                y = (ROW_A_Y if row == 0 else ROW_B_Y) + SLOT_H * (0.35 + 0.3 * p)
                draw_person(world, x, y + 4 * math.sin(t * 9), shirt)

        b = brightness(t, duration)
        light = tree_s * b
        for c0 in clouds:  # soft cloud shadow sweeping left to right
            if c0 <= t < c0 + 30:
                cx = -400 + (t - c0) / 30 * (W + 800)
                d = ((xx - cx) / 380) ** 2 + ((yy - H / 2) / 300) ** 2
                light = light * (1 - 0.35 * np.exp(-d * 2))
        tint = (1.0, 1.0, 1.0) if b > 0.8 else (0.85, 0.95, 1.08)
        light = cv2.resize(light, (W, H), interpolation=cv2.INTER_LINEAR)
        light3 = cv2.merge([light * tint[0], light * tint[1], light * tint[2]])
        frame = cv2.multiply(world, light3, dtype=cv2.CV_32F)
        frame = cv2.warpPerspective(frame, HOMO_OUT, (OW, OH), flags=cv2.INTER_AREA,
                                    borderMode=cv2.BORDER_CONSTANT, borderValue=(55, 95, 60))
        frame = cv2.convertScaleAbs(cv2.add(frame, noise_bank[f % len(noise_bank)]))
        if out is not None:
            out.write(frame)

        if f in gt_times:
            # people and aisle traffic are in view most of the time; "busy" means a car is mid-manoeuvre
            cond = "busy" if parking else ("overcast_evening" if b < 0.85 else "bright_shadows")
            for s, occ in zip(slots, truth):
                gt_rows.append([f, s["id"], int(occ), cond, round(t, 1)])
        if f % (FPS * 30) == 0:
            print(f"  {t:5.0f}s / {duration:.0f}s", flush=True)
    if out is not None:
        out.release()

    with open(DATA / "ground_truth.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["frame", "slot_id", "occupied", "condition", "t"])
        w.writerows(gt_rows)
    n_events = sum(len(e) for e in events)
    video_note = "" if args.labels_only else f"data/videos/lot.mp4 ({OW}x{OH}, {n_frames} frames @ {FPS} fps), "
    print(f"Wrote {video_note}"
          f"data/slots.json ({len(slots)} slots), data/ground_truth.csv "
          f"({len(gt_rows) // len(slots)} frames), {n_events} park/leave events")


if __name__ == "__main__":
    main()
