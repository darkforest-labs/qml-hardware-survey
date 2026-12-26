"""Stall episodes in a public minute-resolution Braket queue dataset.

A stall: the device reports ONLINE and inside its execution window, the normal
queue is not empty, and the queue count never falls, for at least MIN minutes.

Usage: python stalls.py data/braket.csv.gz [stalls.json]
"""

import csv
import gzip
import sys
import json
from datetime import datetime

path = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else None


def num(s):
    return int(s) if s.strip().isdigit() else None


series = {}
with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
    r = csv.reader(fh)
    next(r)
    for ts, dev, status, is_open, normal, priority, jobs in r:
        name = dev.rsplit("/", 1)[-1]
        series.setdefault(name, []).append(
            (datetime.fromisoformat(ts), status, is_open == "True", num(normal))
        )
result = {}
for name, rows in series.items():
    rows.sort()
    up_min = sum(1 for _, s, o, q in rows if s == "ONLINE" and o)
    up_busy = sum(1 for _, s, o, q in rows if s == "ONLINE" and o and q)
    episodes, start, last_q, peak = [], None, None, 0

    def close(end_t):
        global start
        if start is not None:
            episodes.append((start[0], end_t, start[1], peak))
        start = None

    prev_t = None
    for t, s, o, q in rows:
        gap = prev_t is not None and (t - prev_t).total_seconds() > 300
        ok = s == "ONLINE" and o and q is not None and q > 0
        if not ok or gap or (last_q is not None and q is not None and q < last_q):
            close(prev_t if prev_t else t)
            last_q = None
        if ok:
            if start is None:
                start, peak = (t, q), q
            peak = max(peak, q)
            last_q = q
        prev_t = t
    close(prev_t)

    def dur(e):
        return (e[1] - e[0]).total_seconds() / 60

    print(
        f"\n== {name}: {len(rows)} samples, ONLINE and in-window {up_min} min ({up_min / 60:.0f} h), of which queue not empty {up_busy} min ({up_busy / 60:.0f} h)"
    )
    summary = {}
    for m in (30, 60, 120, 240):
        ep = [e for e in episodes if dur(e) >= m]
        tot = sum(dur(e) for e in ep)
        summary[m] = {
            "episodes": len(ep),
            "hours": tot / 60,
            "share_of_busy_uptime": tot / up_busy if up_busy else None,
        }
        print(
            f"   stalls of {m:>3}+ min: {len(ep):>4} episodes, {tot / 60:7.1f} h, {100 * tot / up_busy:5.1f}% of the up-time with a queue, {100 * tot / up_min:5.1f}% of all up-time"
        )
    longest = sorted(episodes, key=dur, reverse=True)[:8]
    for e in longest:
        print(
            f"   {e[0]:%Y-%m-%d %H:%M} to {e[1]:%Y-%m-%d %H:%M} UTC  {dur(e) / 60:5.1f} h  queue {e[2]} -> peak {e[3]}"
        )
    result[name] = {
        "online_in_window_min": up_min,
        "of_which_queue_not_empty_min": up_busy,
        "stalls": summary,
        "longest": [
            {
                "start": e[0].isoformat(),
                "end": e[1].isoformat(),
                "hours": dur(e) / 60,
                "queue_start": e[2],
                "queue_peak": e[3],
            }
            for e in longest
        ],
    }
if out:
    json.dump(result, open(out, "w", encoding="utf-8"), indent=1)
