"""If the queue has not fallen for K minutes, how long until it next falls?

For each device: every minute at which the device is ONLINE and in-window, the
normal queue holds at least QMIN tasks, and the count has not fallen in the
previous K minutes (all K of them ONLINE and in-window). Outcome: minutes until
the next fall. A scheduled pause before the next fall counts as part of the wait,
since a task submitted at that minute would sit through it.

Usage: python rule.py data/braket.csv.gz
"""

import csv
import gzip
import sys
from datetime import datetime

path = sys.argv[1]


def num(s):
    return int(s) if s.strip().isdigit() else None


series = {}
with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
    r = csv.reader(fh)
    next(r)
    for ts, dev, status, is_open, normal, priority, jobs in r:
        series.setdefault(dev.rsplit("/", 1)[-1], []).append(
            (datetime.fromisoformat(ts), status == "ONLINE" and is_open == "True", num(normal))
        )
for name in ("Cepheus-1-108Q", "Garnet"):
    rows = sorted(series[name])
    t = [x[0] for x in rows]
    up = [x[1] for x in rows]
    q = [x[2] for x in rows]
    n = len(rows)
    fall = [False] + [
        q[i] is not None and q[i - 1] is not None and q[i] < q[i - 1] for i in range(1, n)
    ]
    nxt = [None] * n
    last = None
    for i in range(n - 1, -1, -1):
        if fall[i]:
            last = i
        nxt[i] = last
    print(f"\n== {name}")
    for qmin in (1, 10):
        for k in (0, 10, 30, 60):
            waits = []
            for i in range(k, n):
                if not up[i] or q[i] is None or q[i] < qmin:
                    continue
                if k and (
                    not all(up[i - k : i + 1])
                    or any(fall[i - k + 1 : i + 1])
                    or min(x if x is not None else 0 for x in q[i - k : i + 1]) < qmin
                ):
                    continue
                j = nxt[i + 1] if i + 1 < n else None
                if j is None:
                    continue
                waits.append((t[j] - t[i]).total_seconds() / 60)
            if not waits:
                continue
            waits.sort()

            def pct(p):
                return waits[min(len(waits) - 1, int(p * len(waits)))]

            def share(m):
                return 100 * sum(1 for w in waits if w > m) / len(waits)

            print(
                f"   queue >= {qmin:>2}, no fall in the last {k:>2} min: {len(waits):>6} minutes; wait to next fall median {pct(0.5):6.0f} min, p90 {pct(0.9):6.0f}; over 1 h {share(60):4.0f}%, over 3 h {share(180):4.0f}%"
            )
