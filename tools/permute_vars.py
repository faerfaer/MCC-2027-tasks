#!/usr/bin/env python3
"""Переименование переменных в формуле DIMACS.

Применяет перестановку номеров переменных. Число моделей при этом не меняется
ни на единицу: это просто другое имя у тех же переменных. Поэтому любое
расхождение ответов между исходной и переименованной формулой означает, что
счётчик цепляется за запись, а не за структуру.

Перестановка детерминирована: зерно = --seed плюс имя задачи, поэтому прогон
воспроизводится точно. Порядок клауз и литералов внутри клаузы не меняется
(это отдельная, вторая проверка).
"""
import sys, random, argparse, hashlib

ap = argparse.ArgumentParser()
ap.add_argument('src'); ap.add_argument('dst')
ap.add_argument('--seed', type=int, default=20261216)
ap.add_argument('--tag', default='')          # имя задачи, чтобы перестановки различались
ap.add_argument('--shuffle-clauses', action='store_true')
ap.add_argument('--flip-signs', action='store_true')
a = ap.parse_args()

# Зерно берётся из содержимого формулы, а не из имени файла: стенд распаковывает
# задачу во временный файл со случайным именем, и по имени перестановка была бы
# невоспроизводимой. По содержимому она одна и та же при каждом прогоне.
body = open(a.src, 'rb').read()
h = hashlib.sha256(str(a.seed).encode() + b'|' + (a.tag.encode() if a.tag else hashlib.sha256(body).digest())).digest()
rng = random.Random(int.from_bytes(h[:8], 'big'))

n = 0; clauses = []; header = None
with open(a.src) as f:
    for line in f:
        if not line or line[0] == 'c':
            continue
        if line[0] == 'p':
            parts = line.split(); n = int(parts[2]); header = line.rstrip('\n'); continue
        lits = line.split()
        if not lits: continue
        c = [int(x) for x in lits]
        if c and c[-1] == 0: c = c[:-1]
        if c: clauses.append(c)

perm = list(range(1, n + 1)); rng.shuffle(perm)
m = {v: perm[v - 1] for v in range(1, n + 1)}
flip = {v: (rng.random() < 0.5) for v in range(1, n + 1)} if a.flip_signs else {}

out = []
for c in clauses:
    nc = []
    for l in c:
        v = abs(l); s = 1 if l > 0 else -1
        if flip.get(v): s = -s          # замена переменной на её отрицание — число моделей тоже не меняется
        nc.append(s * m[v])
    out.append(nc)
if a.shuffle_clauses: rng.shuffle(out)

with open(a.dst, 'w') as f:
    f.write(f'c permuted seed={a.seed} tag={a.tag}\n')
    f.write(f'p cnf {n} {len(out)}\n')
    for c in out:
        f.write(' '.join(map(str, c)) + ' 0\n')
