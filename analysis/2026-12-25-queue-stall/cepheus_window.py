"""Print one device's queue samples in a time window, thinned to every STEP-th row.

Rows where the status or the in-window flag changes, or the normal queue jumps by
10 or more, are always printed.

Usage: python cepheus_window.py data/braket.csv.gz <start ISO time> <end ISO time> [step]
"""

import csv
import gzip
import sys

path, start, end = sys.argv[1], sys.argv[2], sys.argv[3]
step = int(sys.argv[4]) if len(sys.argv) > 4 else 15


def num(s):
    return int(s) if s.strip().lstrip("-").isdigit() else None


rows = []
with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
    r = csv.reader(fh)
    next(r)
    for ts, dev, status, is_open, normal, priority, jobs in r:
        if "Cepheus" in dev and start <= ts < end:
            rows.append((ts[:19], status, is_open, num(normal), num(priority), num(jobs)))
print("rows in window:", len(rows), "| columns: ts status open normal priority jobs")
prev = None
for i, row in enumerate(rows):
    key = (row[1], row[2])
    jump = prev is not None and None not in (row[3], prev[3]) and abs(row[3] - prev[3]) >= 10
    changed = prev is not None and key != (prev[1], prev[2])
    if i % step == 0 or prev is None or changed or jump or i == len(rows) - 1:
        print(*row, "<-- status/open change" if changed else ("<-- jump" if jump else ""))
    prev = row
