"""End-to-end push latency, measured from a WebSocket client on the same machine.

The server stamps every message with ts (server time.time()). This client logs
time.time() - ts on receipt for N "update" messages and prints avg / p95.
Run backend first, then:  backend/.venv/Scripts/python tools/latency_probe.py [--updates 200]

The dashboard also measures this in the browser and reports it to /api/metrics.
"""
import argparse
import asyncio
import json
import statistics
import time

import websockets


async def main(url, n):
    ms = []
    async with websockets.connect(url) as ws:
        print(f"connected to {url}; waiting for {n} updates (Ctrl+C to stop early)")
        try:
            while len(ms) < n:
                msg = json.loads(await ws.recv())
                if msg["type"] == "update":
                    ms.append((time.time() - msg["ts"]) * 1000)
                    if len(ms) % 20 == 0:
                        print(f"  {len(ms)} updates, avg {statistics.fmean(ms):.2f} ms")
        except (KeyboardInterrupt, asyncio.CancelledError):
            pass
    if ms:
        s = sorted(ms)
        print(f"\nupdates={len(s)}  avg={statistics.fmean(s):.2f} ms  "
              f"p95={s[int(0.95 * (len(s) - 1))]:.2f} ms  max={s[-1]:.2f} ms")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="ws://localhost:8000/ws/slots")
    ap.add_argument("--updates", type=int, default=200)
    a = ap.parse_args()
    asyncio.run(main(a.url, a.updates))
