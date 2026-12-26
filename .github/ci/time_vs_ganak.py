#!/usr/bin/env python3
"""Время против Ganak (ENGINE_VISION/TIME_VS_GANAK_METHOD.md Движка). Инфраструктура, 18.12.

  time_vs_ganak.py --ours имя=DIR[,DIR2…][:файл] … --ganak имя=DIR[,DIR2…][:файл] … [--min-t 0.5] [--sha 'наш=…; ganak=…']

DIR — распакованная ветка results/stand-<метка>; несколько DIR через запятую — повторы (берётся минимум времени).
Файл — имя CSV стенда без .csv (по умолчанию: lisa для наших, ganak для Ganak).
Мера на решённых обоими: G — среднее геом. t_наш/t_Ganak (задачи, где оба < min-t, в G не входят), P4 — доля t_наш ≤ 4·t_Ganak.
Отдельно: только мы / только Ganak (списки). По семействам и всего. Неверные (числа не совпали) → код 1.
"""
import argparse, csv, math, os, sys
from collections import defaultdict
csv.field_size_limit(10**9)

ap = argparse.ArgumentParser()
ap.add_argument('--ours', action='append', default=[])
ap.add_argument('--ganak', action='append', default=[])
ap.add_argument('--min-t', type=float, default=0.5)
ap.add_argument('--sha', default='')
o = ap.parse_args()


def load(spec, default):
    name, _, rest = spec.partition('='); dirs, _, fn = rest.partition(':'); fn = fn or default
    t, cnt, fam, ids = {}, {}, {}, set()
    for d in dirs.split(','):
        p = os.path.join(d, f'{fn}.csv')
        if not os.path.exists(p): print(f'> нет {p}'); continue
        for r in csv.DictReader(open(p)):
            ids.add(r['id']); fam[r['id']] = r.get('family', '?')
            if r['result'] == 'SOLVED':
                x = float(r['time_s']); t[r['id']] = min(t.get(r['id'], x), x); cnt[r['id']] = r['count'].strip()
    return name, t, cnt, fam, ids


O = [load(s, 'lisa') for s in o.ours]; G = [load(s, 'ganak') for s in o.ganak]
bad = 0
print(f'# Время против Ganak{(" — " + o.sha) if o.sha else ""}\n')
for on, ot, oc, of, oi in O:
    for gn, gt, gc, gf, gi in G:
        ids = oi & gi
        w = [k for k in set(ot) & set(gt) & ids if oc[k] != gc[k]]
        bad += len(w)
        print(f'## {on} против {gn}: задач {len(ids)} · решили мы {len(set(ot) & ids)} · Ganak {len(set(gt) & ids)} · оба {len(set(ot) & set(gt) & ids)}'
              f' · неверных {len(w)}' + (f' ({", ".join(w[:5])})' if w else ''))
        print('\n| семейство | оба | в G | G = геом. t_наш/t_Ganak | P4 | только мы | только Ganak |\n|---|---|---|---|---|---|---|')
        fams = defaultdict(set)
        for k in ids: fams[of.get(k) or gf.get(k, '?')].add(k)
        tot = {'both': set(), 'lg': [], 'only_o': set(), 'only_g': set()}
        for f in sorted(fams) + ['ВСЕГО']:
            F = set().union(*fams.values()) if f == 'ВСЕГО' else fams[f]
            both = set(ot) & set(gt) & F
            lg = [math.log(max(ot[k], 1e-3) / max(gt[k], 1e-3)) for k in both if max(ot[k], gt[k]) >= o.min_t]
            p4 = sum(1 for k in both if ot[k] <= 4 * gt[k]) / len(both) if both else float('nan')
            oo = (set(ot) - set(gt)) & F; og = (set(gt) - set(ot)) & F
            g = f'{math.exp(sum(lg) / len(lg)):.2f}' if lg else '—'
            print(f'| {"**ВСЕГО**" if f == "ВСЕГО" else f} | {len(both)} | {len(lg)} | {g} | {p4:.2f} | {len(oo)} | {len(og)} |')
        oo = sorted((set(ot) - set(gt)) & ids); og = sorted((set(gt) - set(ot)) & ids, key=lambda k: gt[k])
        print(f'\nТолько мы ({len(oo)}): ' + ', '.join(f'{k.split("/")[-1]} {ot[k]:.1f}с' for k in oo[:40]))
        print(f'\nТолько Ganak ({len(og)}): ' + ', '.join(f'{k.split("/")[-1]} {gt[k]:.1f}с' for k in og[:60]) + '\n')
sys.exit(1 if bad else 0)
