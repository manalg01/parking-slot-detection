Processing time per frame, 200 frames at 960x540, measured with time.perf_counter().
Debounce adds 5 frames / 10 fps = 500 ms before a change is accepted.

| Slots | Avg (ms) | 95th pct (ms) | Max fps |
|---|---|---|---|
| 24 | 7.83 | 9.35 | 128 |
| 48 | 10.14 | 11.57 | 99 |
| 96 | 14.52 | 15.60 | 69 |
| 192 | 24.32 | 26.26 | 41 |
