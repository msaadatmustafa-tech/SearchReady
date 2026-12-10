# Benchmark results

Run `python benchmark.py` from the repository root. The script generates deterministic synthetic input and validates page, link or SKU counts for every workload. Each time is wall-clock analysis time, measured three times using Python's monotonic performance counter.

Environment: Windows build 26300, Python 3.11.9, local workspace. Filesystem cache was not cleared between runs. Input generation and JSON serialization are outside the measured interval. Result size is the unindented JSON byte count. Measurements are observations on this machine and dataset.

| Pages | Links | Input bytes | Report bytes | Runs (seconds) | Median (seconds) |
| ---: | ---: | ---: | ---: | --- | ---: |
| 200 | 1600 | 403870 | 78547 | 3.6016, 0.9000, 0.8201 | 0.9000 |
| 1000 | 8000 | 2020670 | 392150 | 18.0077, 4.4214, 4.9668 | 4.9668 |
| 2000 | 16000 | 4044670 | 784151 | 27.2763, 9.9222, 9.5371 | 9.9222 |

Each page includes eight distinct links and identical visible template text across the snapshot. The workload exercises directory traversal, graph accounting and duplicate-group reporting.
