"""List every fall of the Cepheus normal queue count in a time window.

Also prints gaps between samples and the spans of each status and in-window flag.

Usage: python falls.py data/braket.csv.gz <start ISO time> <end ISO time>
"""

import csv
import gzip
import sys
from datetime import datetime

path, start, end = sys.argv[1], sys.argv[2], sys.argv[3]


def num(s):
    return int(s) if s.strip().isdigit() else None


rows = []
with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
    r = csv.reader(fh)
    next(r)
    for ts, dev, status, is_open, normal, priority, jobs in r:
        if "Cepheus" in dev and start <= ts < end:
            rows.append((ts[:19], status, is_open, num(normal)))
print("samples:", len(rows), "missing queue values:", sum(1 for x in rows if x[3] is None))
gaps = [
    (a[0], b[0])
    for a, b in zip(rows, rows[1:])
    if (datetime.fromisoformat(b[0]) - datetime.fromisoformat(a[0])).total_seconds() > 150
]
print("gaps over 2.5 min between samples:", gaps[:10], len(gaps))
print("every fall of the normal queue in the window:")
prev = None
for row in rows:
    if prev and None not in (row[3], prev[3]) and row[3] < prev[3]:
        print(
            "  ",
            prev[0],
            prev[3],
            "->",
            row[0],
            row[3],
            row[1],
            "open" if row[2] == "True" else "closed",
        )
    prev = row
print("status/open spans:")
span = None
last = None
for row in rows:
    key = (row[1], row[2])
    if span is None or span[0] != key:
        if span:
            print("  ", span[1], "to", last, span[0])
        span = (key, row[0])
    last = row[0]
print("  ", span[1], "to", last, span[0])
