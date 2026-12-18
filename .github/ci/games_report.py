#!/usr/bin/env python3
"""«Счёт по играм» (свод v3, раздел 0; INFRA_REVIEW_SVOD2 п. 3.3). Инфраструктура, 18.12.

  games_report.py --mode top=DIR1042,DIRWIDE --mode bottom=… --mode fusion=… \
                  --rival ganak=DIR1042,DIRWIDE:ganak --rival dpmc=…:dpmc [--game top=ganak,sharpsattd] [--game bottom=dpmc,tidid]

DIR — распакованная ветка results/stand-<метка> (1042) или results/wide-<метка> (широкий набор); «-» — нет.
Наши режимы: решено = хоть одним из lisa/integ. Соперник: файл <имя>.csv (по умолчанию ganak.csv) в тех же ветках.
Игры: TOP — против Ganak (и SharpSAT-TD, если есть); BOTTOM — против DPMC/TiDiDi; FUSION — против лучшего из всех
соперников и против лучшего из своих двух режимов. Выигрыш сочетания = |FUSION| − max(|TOP|, |BOTTOM|) и
задачи FUSION вне TOP ∪ BOTTOM. Неверные: число режима ≠ числу другого режима или соперника на общей задаче → код 1.
Задачи с проекцией (c ind / c p show) соперников в сверке не участвуют, если передан --proj.
"""
import argparse, csv, os, sys
from collections import Counter, defaultdict
csv.field_size_limit(10**9)

ap = argparse.ArgumentParser()
ap.add_argument('--mode', action='append', default=[])
ap.add_argument('--rival', action='append', default=[])
ap.add_argument('--game', action='append', default=[])
ap.add_argument('--proj', default=None)
o = ap.parse_args()

GAMES = {'top': ['ganak', 'ganakp1', 'sharpsattd'], 'bottom': ['dpmc', 'tidid'], 'fusion': None}
for g in o.game:
    k, v = g.split('=', 1); GAMES[k] = v.split(',')


def rows(d, names):
    out = []
    if not d or d == '-': return out
    for sub in ('', 'stand/wide/results'):
        for n in names:
            p = os.path.join(d, sub, f'{n}.csv')
            if os.path.exists(p): out += list(csv.DictReader(open(p)))
    return out


def load(spec, names):
    """spec 'DIR1042,DIRWIDE' → ({id: count}, {id: family}, set(ids прогона))"""
    sol, fam, ids = {}, {}, set()
    for d in spec.split(','):
        for r in rows(d, names):
            ids.add(r['id']); fam[r['id']] = r.get('family', '?')
            if r.get('result') == 'SOLVED': sol.setdefault(r['id'], r['count'].strip())
    return sol, fam, ids


proj = {r['short'] for r in csv.DictReader(open(o.proj))} if o.proj and os.path.exists(o.proj) else set()
M, R, FAM, IDS = {}, {}, {}, set()
for m in o.mode:
    k, v = m.split('=', 1); s, f, i = load(v, ['lisa', 'integ']); M[k] = s; FAM.update(f); IDS |= i
for r in o.rival:
    k, v = r.split('=', 1); spec, _, fn = v.partition(':'); s, f, i = load(spec, [fn or k]); R[k] = s; FAM.update(f)
    if not i: print(f'> соперник {k}: нет данных ({spec})')

short = lambda k: k.split('/')[-1]
# сверка чисел: режимы между собой и с соперниками
wrong = []
allsrc = list(M.items()) + [(k, v) for k, v in R.items()]
for i, (a, sa) in enumerate(allsrc):
    for b, sb in allsrc[i + 1:]:
        for k in set(sa) & set(sb):
            if (a in R or b in R) and short(k) in proj: continue
            if sa[k] != sb[k]: wrong.append((k, a, b))

fams = sorted({FAM.get(k, '?') for k in IDS})
print(f'# Счёт по играм — задач {len(IDS)}; режимы: {", ".join(f"{k} {len(set(v) & IDS)}" for k, v in M.items())}; '
      f'соперники (на задачах прогона): {", ".join(f"{k} {len(set(v) & IDS)}" for k, v in R.items()) or "нет"}\n')
print(f'**Неверных/расхождений: {len(wrong)}**' + ''.join(f'\n- {k}: {a} ≠ {b}' for k, a, b in wrong[:20]) + '\n')


def game(mode, rivals):
    if mode not in M: return
    S = {k for k in M[mode] if k in IDS}
    if rivals is None:  # FUSION
        rv = [r for r in R]
        best = set().union(*[set(R[r]) & IDS for r in rv]) if rv else set()
        own = [m for m in ('top', 'bottom') if m in M]
        both = set().union(*[set(M[m]) & IDS for m in own]) if own else set()
        mx = max((len(set(M[m]) & IDS) for m in own), default=0)
        print(f'## FUSION: {len(S)} · все соперники вместе {len(best)} · FUSION сверх них {len(S - best)} · они сверх FUSION {len(best - S)}')
        if own:
            print(f'- **выигрыш сочетания:** FUSION − max({", ".join(o.upper() for o in own)}) = **{len(S) - mx}**; '
                  f'FUSION вне {" ∪ ".join(o.upper() for o in own)}: **{len(S - both)}**; потеряно против своих режимов: {len(both - S)}')
        cols = [('FUSION', S), ('соперники', best)] + ([('свои режимы', both)] if own else [])
    else:
        rv = [r for r in rivals if r in R]
        if not rv: print(f'## {mode.upper()}: {len(S)} · соперников нет в данных ({", ".join(rivals)})\n'); return
        best = set().union(*[set(R[r]) & IDS for r in rv])
        print(f'## {mode.upper()}: {len(S)} против {" / ".join(f"{r} {len(set(R[r]) & IDS)}" for r in rv)} · '
              f'выиграно (мы — да, они — нет) {len(S - best)} · проиграно {len(best - S)}')
        cols = [(mode.upper(), S)] + [(r, set(R[r]) & IDS) for r in rv]
    print('\n| семейство | N | ' + ' | '.join(c for c, _ in cols) + ' | выиграно | проиграно |')
    print('|---|---|' + '---|' * (len(cols) + 2))
    for f in fams:
        F = {k for k in IDS if FAM.get(k) == f}
        a = cols[0][1] & F; b = cols[1][1] & F if len(cols) > 1 else set()
        if not (a or b): continue
        print(f'| {f} | {len(F)} | ' + ' | '.join(str(len(c & F)) for _, c in cols) + f' | {len(a - b)} | {len(b - a)} |')
    print()


for m in ('top', 'bottom', 'fusion'):
    if m in M: game(m, GAMES.get(m))
sys.exit(1 if wrong else 0)
