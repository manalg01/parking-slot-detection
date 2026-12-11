# ParkSmart

**Computer Vision Empty Parking Lot Slot Detection and Emissions Minimizer**
BMSIT&M, Dept. of CSE · Environmental Science Project (BCSP508), V Sem
Team: Manal Gupta, Gagan H S, Poojit Sriram, Tanish Rao · Guide: Prof. Radhika S K

ParkSmart reads a fixed camera view of a parking bay. It marks each slot Free or Occupied using plain OpenCV (no training, no GPU), pushes changes to a React dashboard over WebSockets, and converts the search time it saves into fuel and CO₂ avoided.

```
Video input ──► Vision engine ──────────► FastAPI backend ─────────► React dashboard
MP4 / RTSP      gray → CLAHE → blur →     /ws/slots (push changes)   counters, slot grid,
~10 fps         adaptive threshold →      /api/status, /history,     guidance, emissions,
                median → dilate →         /metrics, /config, /docs   occupancy chart,
                pixel ratio per polygon   Emissions engine           /display gate screen
                → debounce (N frames)
                      ▲
                 data/slots.json (polygons, drawn once)
```

## Repository layout

```
backend/
  vision/roi_picker.py   draw slot polygons once → data/slots.json (+ screenshot)
  vision/detector.py     preprocessing + occupancy decision (per-slot thresholds supported)
  vision/smoothing.py    debounce: a change must hold N frames
  vision/preview.py      overlay window: green/red slots with ratios (+/- tunes threshold live)
  emissions.py           Emissions Minimizer engine
  main.py                FastAPI app + WebSocket + vision loop
  config.py              all settings (each can be overridden by an environment variable)
frontend/                React + Tailwind v4 + Recharts (Vite)
tools/
  make_demo_video.py     synthetic lot clip + slots.json + ground truth (for development only)
  calibrate.py           ratio histograms → suggested threshold (--apply writes config.py)
  evaluate.py            accuracy / precision / recall table per lighting condition
  benchmark.py           processing time + 48/96/192-slot scaling test
  latency_probe.py       end-to-end push latency from a WebSocket client
  fake_feed.py           fake backend for UI work (no OpenCV/video needed)
tests/                   pytest: emissions worked example, debouncer, detector, API
data/                    slots.json, ground_truth.csv, videos/, generated results
```

## Setup (Windows; macOS/Linux in brackets)

Requires Python 3.10+ and Node.js 18+.

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate             # [source .venv/bin/activate]
pip install -r requirements.txt

cd ..\frontend
npm install
```

## Run the demo

The repo can produce a synthetic clip, so everything runs before you have real footage. `lot.mp4` is not in Git (33 MB). Generate it once, which takes about 25 minutes:

```bash
backend\.venv\Scripts\python tools\make_demo_video.py
```

Then, in two terminals:

```bash
# terminal 1 – backend
cd backend
.venv\Scripts\activate
uvicorn main:app --reload --port 8000
# check http://localhost:8000/api/status and http://localhost:8000/docs

# terminal 2 – dashboard
cd frontend
npm run dev
# open http://localhost:5173  (gate screen: http://localhost:5173/display)
```

Optional overlay window for the demo video. Record it side by side with the dashboard:

```bash
cd backend
python -m vision.preview          # q quit, space pause, +/- threshold
```

To build the UI without the vision engine, run `python tools\fake_feed.py` instead of uvicorn.

## Using your own footage (do this before the review)

The synthetic clip is for development. The report must use your own lot.

1. **Record** a 10–15 minute clip from a fixed, elevated spot at a busy time. Record a second clip in shade or evening light if you can. Never move the camera between clips. Save it as `data/videos/lot.mp4`, or set `VIDEO_SOURCE`.
2. **Draw slots:** `cd backend && python -m vision.roi_picker`. Left-click 4 corners per slot. Keys `1`–`9` set the zone ("Row A", "Row B", …), `u` undoes, `s` saves (this also writes `data/slots_overlay.png` for the report), and `q` quits. Keep polygons slightly inside the painted lines.
3. **Label frames:** pick 30–50 frames at least 10 s apart. Write `data/ground_truth.csv` with the columns `frame,slot_id,occupied,condition`. `condition` is optional and groups the results table: use `bright_shadows`, `overcast_evening` or `busy`. `frame` is the 0-based frame index in the video. Re-check about 10% of the labels before scoring.
4. **Calibrate:** `python ..\tools\calibrate.py --per-slot`, then `--apply` once you are happy with the value. Put the histogram (`data/calibration_histogram.png`) in the report. Calibrate on one half of the labelled frames and run `evaluate.py` on the other half, so the accuracy figure is not measured on the same frames the threshold was tuned on.
5. **Evaluate:** `python ..\tools\evaluate.py` → `data/results_accuracy.md`.
6. **Time it:** `python ..\tools\benchmark.py` → `data/results_latency.md`. With the backend and dashboard running, also run `python ..\tools\latency_probe.py --updates 200`. The browser's own figure is in the dashboard footer and at `/api/metrics`.

For a live camera later, set `VIDEO_SOURCE=rtsp://user:pass@ip:554/stream` as an environment variable. Never commit the password. Live sources are read on a separate thread that keeps only the newest frame, so lag doesn't build up.

## Results on the synthetic clip

> These numbers come from **generated footage with exact labels**. The threshold was also calibrated on those same frames. They show that the pipeline and the test harness work. They are **not** the accuracy claim for the report: rerun every step on your own footage.

Clip: 6 min, 960×540, 24 slots, 58 park/leave events, people crossing empty slots, a tree shadow, cloud shadows, then overcast and evening light. Settings: CLAHE on, block 25, C 10, threshold 0.278.

| Condition | Frames | Slot decisions | Accuracy | Precision | Recall |
|---|---|---|---|---|---|
| Bright sun, shadows | 12 | 288 | 100.0% | 100.0% | 100.0% |
| Overcast / evening | 13 | 312 | 100.0% | 100.0% | 100.0% |
| Busy, cars moving | 11 | 264 | 100.0% | 100.0% | 100.0% |
| **Overall** | 36 | 864 | 100.0% | 100.0% | 100.0% |

Ablation on the same frames, each with its own best threshold. It shows why CLAHE was added:

| Preprocessing | Best accuracy | Overcast / evening |
|---|---|---|
| Guide chain, C = 16 (no CLAHE) | 90.0% | 93.1% (low light removes car edges) |
| + CLAHE, C = 16 | 99.7% | 100% |
| + CLAHE, C = 10 (chosen) | 100% | 100% |

Processing time per frame on this laptop (`benchmark.py`, 200 frames):

| Slots | Avg (ms) | 95th pct (ms) |
|---|---|---|
| 24 | 7.8 | 9.4 |
| 48 | 10.1 | 11.6 |
| 96 | 14.5 | 15.6 |
| 192 | 24.3 | 26.3 |

End-to-end push latency (server → client on the same machine): about 1 ms on average (`latency_probe.py`). The debounce adds 5 frames ÷ 10 fps = 0.5 s before a change is accepted. The < 500 ms target therefore refers to push latency *after* a decision.

## Emissions model

```
t_saved   = T_baseline − T_guided            = 4.5 − 0.5 = 4.0 min per car
F_saved   = N × t_saved / 60 × r             (litres)
CO2_saved = F_saved × EF                     (kg)
```

| Constant | Value | Source / status |
|---|---|---|
| T_baseline | 4.5 min | Review-1 estimate. **Replace it with your own stopwatch survey of 15–20 drivers** (`T_BASELINE_MIN` in config.py) |
| T_guided | 0.5 min | Review-1 target (< 30 s) |
| r (idle burn) | 0.6 L/h | Approximate value for a small petrol car; check it against the EPA reference [8] |
| EF petrol | 2.31 kg CO₂/L | Standard combustion factor |
| EF diesel | 2.68 kg CO₂/L | Standard combustion factor |

Worked example: 200 cars → 800 min → 8.0 L → 18.5 kg CO₂. This is checked in `tests/test_emissions.py`. The dashboard's fuel picker (petrol, diesel, or a 70/30 fleet mix) recomputes CO₂ in the browser. These figures are **modelled, not measured at the tailpipe**. Slots that are already occupied when the backend starts are not counted as guided cars.

## Changes from the project guide's skeletons

- **CLAHE step** added before the blur, and C lowered from 16 to 10. See the ablation table above. Both can be switched or changed in `config.py` (`USE_CLAHE`, `ADAPTIVE_C`).
- **Per-slot thresholds:** add `"threshold": 0.2` to any slot in `slots.json`. `calibrate.py --per-slot` suggests values.
- **Resolution-independent polygons:** points are scaled whenever the video size differs from the `frame_size` stored in `slots.json`.
- **Backend robustness:**
  - The vision loop catches errors, logs them and reopens the source.
  - MP4s play in real time; frames are skipped to hit `PROCESS_FPS`.
  - Broadcasting iterates over a copy of the client set, which avoids a crash when a browser disconnects mid-send.
- **History interval** is 10 s, so the demo chart fills quickly. Set `HISTORY_INTERVAL_S=60` for a real lot. History is kept in memory; SQLite is a listed extra.
- **Added endpoints:** `/api/metrics` (processing time, browser-reported push latency, errors) and `/api/config` (model constants shown on the dashboard).

## Tests

```bash
backend\.venv\Scripts\python -m pytest tests -q
```

The suite covers the emissions worked example, the debouncer (brief flickers are ignored), the detector (car vs. empty, per-slot override, resizing) and the API (`/api/status`, WebSocket snapshot, latency report, `/docs`).

Robustness checks from the guide that the synthetic clip exercises:

- People walking through empty slots don't flip them.
- Shadows don't flip neighbouring slots.
- Stopping and restarting the backend makes the dashboard show a "Disconnected" banner, then reconnect with a fresh snapshot.
- The 50+ slot test is in `benchmark.py`.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Every slot Occupied | Raise `THRESHOLD` or `ADAPTIVE_C`; recalibrate |
| Every slot Free | Lower `THRESHOLD`; check that `frame_size` in slots.json matches the video |
| Slots flicker | Raise `DEBOUNCE_FRAMES`; shrink the polygons inside the painted lines |
| One shaded slot always wrong | Give it its own `"threshold"` in slots.json |
| Boxes don't line up | The camera moved: redraw ROIs |
| `cv2.imshow` crashes (server/WSL) | Run the picker/preview on a laptop with a screen; the backend never uses imshow |
| CORS error | Add the dashboard URL to `CORS_ORIGINS` |
| WebSocket drops | Check the uvicorn terminal; `/api/metrics` shows `last_error` |

## Future work (out of scope this semester)

Per-slot learned thresholds, night mode (IR camera or lot lighting), multi-camera stitching, licence-plate reading, booking and payments, a mobile app, and persistent history in a database for planners.
