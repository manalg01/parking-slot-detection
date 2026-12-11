"""Starts the real FastAPI app on a tiny generated video and checks the API."""
import importlib
import json
import os
import sys

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    d = tmp_path_factory.mktemp("lot")
    video = d / "clip.mp4"
    out = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), 10, (200, 100))
    for _ in range(20):
        out.write(np.full((100, 200, 3), 90, np.uint8))
    out.release()
    (d / "slots.json").write_text(json.dumps({"frame_size": [200, 100], "slots": [
        {"id": "S01", "zone": "Row A", "points": [[10, 10], [90, 10], [90, 90], [10, 90]]},
        {"id": "S02", "zone": "Row A", "points": [[110, 10], [190, 10], [190, 90], [110, 90]]}]}))
    os.environ.update(VIDEO_SOURCE=str(video), SLOTS_PATH=str(d / "slots.json"))
    for m in ("config", "main"):
        sys.modules.pop(m, None)
    main = importlib.import_module("main")
    with TestClient(main.app) as c:
        yield c
    for k in ("VIDEO_SOURCE", "SLOTS_PATH"):
        os.environ.pop(k, None)
    sys.modules.pop("config", None)


def test_status_shape(client):
    s = client.get("/api/status").json()
    assert s["type"] == "snapshot"
    assert s["summary"]["total"] == 2
    assert {x["id"] for x in s["slots"]} == {"S01", "S02"}
    assert set(s["emissions"]) >= {"cars_guided", "idle_min_saved", "fuel_l_saved", "co2_kg_saved"}


def test_websocket_snapshot_and_latency_report(client):
    with client.websocket_connect("/ws/slots") as ws:
        msg = ws.receive_json()
        assert msg["type"] == "snapshot" and len(msg["slots"]) == 2
        ws.send_text(json.dumps({"type": "latency", "ms": 12.5}))
    m = client.get("/api/metrics").json()
    assert m["end_to_end"]["count"] >= 1


def test_history_and_docs(client):
    assert isinstance(client.get("/api/history").json(), list)
    assert client.get("/docs").status_code == 200
