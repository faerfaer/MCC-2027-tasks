#!/usr/bin/env python3
"""Н-40: из полных наборов MCC убрать совпадения с нашими задачами и отобрать выборку.

Совпадение — по отпечатку набора клауз (h1) ИЛИ по отпечатку после распространения единиц (h2):
второе ловит задачи, отличающиеся только единичными клаузами и порядком.
Расслоение — по (год, набор, разряд размера), чтобы выборка не съехала в сторону крупных наборов.
"""
import argparse, csv, random, re, sys
from collections import defaultdict, Counter

def set_name(path):
    parts = [p for p in path.split('/') if p]
    for p in parts[:-1]:
        if re.fullmatch(r'(track\d|mc\d{4}|cnf|instances?|benchmarks?)', p, re.I):
            continue
        # MC2023_Track1_Set4_RoboticPlanning_Vin_2022-08-11 -> RoboticPlanning_Vin
        m = re.match(r'MC\d{4}[_-]Track\d[_-]Set\d+[_-](.+?)(?:[_-]\d{4}-\d{2}-\d{2})?$', p, re.I)
        return m.group(1) if m else p
    base = parts[-1]
    base = re.sub(r'\.(cnf|xz|gz|bz2)$', '', base, flags=re.I)
    m = re.match(r'([A-Za-z][A-Za-z_\-]{2,})', base)
    return m.group(1) if m else 'прочее'

def size_bucket(n):
    n = int(n)
    for lim, name in ((10**5,'до 100 КБ'),(10**6,'до 1 МБ'),(10**7,'до 10 МБ'),(10**8,'до 100 МБ')):
        if n < lim: return name
    return 'больше 100 МБ'

ap = argparse.ArgumentParser()
ap.add_argument('all_tsv'); ap.add_argument('ours_csv')
ap.add_argument('--count', type=int, default=1500)
ap.add_argument('--seed', type=int, default=1712)
ap.add_argument('--out', required=True); ap.add_argument('--report', required=True)
a = ap.parse_args()

ours1, ours2 = set(), set()
for r in csv.DictReader(open(a.ours_csv)):
    ours1.add(r['h1']); ours2.add(r['h2'])

rows, skipped = [], Counter()
for line in open(a.all_tsv):
    f = line.rstrip('\n').split('\t')
    if len(f) == 5:                      # старый вид: отпечаток одним полем через пробелы
        f = f[:4] + f[4].split()
    if len(f) < 9: skipped['строка не разобрана'] += 1; continue
    year, rid, path, size, h1, h2, nv, nc, status = f[:9]
    if status != 'ok': skipped['не посчитано или противоречие на единицах'] += 1; continue
    if h1 == 'нет_пары':   # ни одна наша задача не имеет таких n и m — совпадение невозможно
        rows.append(dict(year=year, record=rid, path=path, bytes=size, h1='', h2='', nvars=nv, nclauses=nc)); continue
    if '2024' in path or '2024' in rid: skipped['2024 — пропущено заслоном'] += 1; continue
    rows.append(dict(year=year, record=rid, path=path, bytes=size, h1=h1, h2=h2, nvars=nv, nclauses=nc))

stage = {'всего формул в наборах': len(rows)}
rows = [r for r in rows if not r['h1'] or r['h1'] not in ours1]; stage['после снятия совпадений по набору клауз'] = len(rows)
rows = [r for r in rows if not r['h2'] or r['h2'] not in ours2]; stage['после снятия совпадений по единицам'] = len(rows)

seen, uniq = set(), []
for r in sorted(rows, key=lambda x: (x['year'], x['path'])):
    if r['h1'] and r['h1'] in seen: continue
    if r['h1']: seen.add(r['h1'])
    uniq.append(r)
stage['после снятия копий внутри наборов'] = len(uniq)

groups = defaultdict(list)
for r in uniq:
    r['set'] = set_name(r['path'])
    groups[(r['year'], r['set'], size_bucket(r['bytes']))].append(r)

rnd = random.Random(a.seed)
for g in groups.values(): rnd.shuffle(g)
keys = sorted(groups)                      # порядок не зависит от словаря
picked, i = [], 0
while len(picked) < a.count:                # по кругу: каждому слою по одной, пока не наберём
    moved = False
    for k in keys:
        if groups[k]:
            picked.append(groups[k].pop()); moved = True
            if len(picked) >= a.count: break
    if not moved: break
    i += 1

picked.sort(key=lambda r: (r['year'], r['set'], r['path']))
w = csv.writer(open(a.out, 'w', newline=''))
w.writerow(['id','year','record','path','set','bytes','nvars','nclauses','h1'])
for r in picked:
    w.writerow([f"wide/{r['year']}/{r['path']}", r['year'], r['record'], r['path'], r['set'],
                r['bytes'], r['nvars'], r['nclauses'], r['h1']])

with open(a.report, 'w') as f:
    f.write(f"# Н-40: широкий набор, зерно {a.seed}\n\n## Отсев\n\n")
    for k, v in stage.items(): f.write(f"- {k}: **{v}**\n")
    for k, v in skipped.items(): f.write(f"- пропущено, {k}: {v}\n")
    f.write(f"\nОтобрано: **{len(picked)}** из {a.count} запрошенных, слоёв {len(groups)}.\n")
    f.write("\n## По годам\n\n| Год | В наборе после отсева | Отобрано |\n|---|---|---|\n")
    cu, cp = Counter(r['year'] for r in uniq), Counter(r['year'] for r in picked)
    for y in sorted(cu): f.write(f"| {y} | {cu[y]} | {cp[y]} |\n")
    f.write("\n## Крупнейшие наборы в выборке\n\n| Набор | Отобрано |\n|---|---|\n")
    for s, n in Counter(r['set'] for r in picked).most_common(25): f.write(f"| {s} | {n} |\n")
print(f"отобрано {len(picked)}; список {a.out}")
