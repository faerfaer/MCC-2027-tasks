#!/usr/bin/env python3
"""Убрать столбец stderr_tail (телеметрию движков) из CSV на месте — перед выгрузкой артефакта открытого стенда."""
import csv, sys
csv.field_size_limit(10**9)
for p in sys.argv[1:]:
    try:
        rows = list(csv.DictReader(open(p, newline='')))
    except FileNotFoundError:
        continue
    if not rows or 'stderr_tail' not in rows[0]:
        continue
    keys = [k for k in rows[0] if k != 'stderr_tail']
    with open(p, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction='ignore'); w.writeheader(); w.writerows(rows)
