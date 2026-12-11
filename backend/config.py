"""ParkSmart settings.

Paths are resolved from the repository root, so scripts work no matter which
folder you run them from. Any value can be overridden with an environment
variable of the same name, e.g.  set VIDEO_SOURCE=rtsp://...  (never commit a
real camera password; keep it in the environment).
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def _env(name, default, cast=str):
    value = os.environ.get(name)
    return default if value is None else cast(value)


# MP4 path now; later an RTSP URL such as rtsp://user:pass@ip:554/stream
VIDEO_SOURCE = _env("VIDEO_SOURCE", str(DATA / "videos" / "lot.mp4"))
SLOTS_PATH = _env("SLOTS_PATH", str(DATA / "slots.json"))
GROUND_TRUTH_PATH = _env("GROUND_TRUTH_PATH", str(DATA / "ground_truth.csv"))

# Vision engine (calibrate THRESHOLD with tools/calibrate.py on your own footage)
THRESHOLD = _env("THRESHOLD", 0.278, float)   # white-pixel ratio that means Occupied
ADAPTIVE_BLOCK = _env("ADAPTIVE_BLOCK", 25, int)  # must be odd
ADAPTIVE_C = _env("ADAPTIVE_C", 10, int)    # guide default 16; 10 calibrated with CLAHE on
USE_CLAHE = _env("USE_CLAHE", "1") not in ("0", "false", "False")  # local contrast boost for dim light
DEBOUNCE_FRAMES = _env("DEBOUNCE_FRAMES", 5, int)
PROCESS_FPS = _env("PROCESS_FPS", 10, float)

# Backend
HISTORY_INTERVAL_S = _env("HISTORY_INTERVAL_S", 10, float)  # 60 for a real lot; 10 so the demo chart fills quickly
HISTORY_MAX_POINTS = 24 * 60 * 6
CORS_ORIGINS = _env("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")

# Emissions Minimizer constants (see README for sources)
T_BASELINE_MIN = _env("T_BASELINE_MIN", 4.5, float)  # replace with your stopwatch survey average
T_GUIDED_MIN = _env("T_GUIDED_MIN", 0.5, float)
BURN_L_PER_H = _env("BURN_L_PER_H", 0.6, float)
EF_PETROL = 2.31
EF_DIESEL = 2.68
