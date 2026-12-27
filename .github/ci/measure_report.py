"""Мера 2542 (решение владельца 18.12 08:20, п. 4): 1042 задачи MCC + широкий набор 1500, равные лимиты, Ganak — планка.
Сводит итоги прогонов Stand (results/stand-<метка>: lisa.csv, integ.csv) и WideStand
(results/wide-<метка>: stand/wide/results/*.csv) для конфигурации A и (необязательно) B.

python3 measure_report.py --a DIR_A_1042 DIR_A_WIDE [--b DIR_B_1042 DIR_B_WIDE] --refs refs1.csv [refs2.csv …]
    --ganak G_1042.csv G_WIDE.csv --ganak-limit 30 [--proj proj.csv] [--names A B] > report.md

Любая папка может быть «-» (этой части нет). Решено конфигурацией = решено Лизой или Интеграцией.
Неверное — число не совпало с эталоном (refs, Ganak/d4-судьи) или с другой конфигурацией/счётчиком.
Задачи с проекцией в заголовке (proj.csv WideStand) в сравнение с Ganak не входят."""
import argparse, csv, os, sys
from collections import Counter, defaultdict

csv.field_size_limit(10**9)
ap = argparse.ArgumentParser()
ap.add_argument('--a', nargs=2, required=True); ap.add_argument('--b', nargs=2)
ap.add_argument('--refs', nargs='*', default=[]); ap.add_argument('--hyp', default=''); ap.add_argument('--ganak', nargs=2, default=['-', '-'])
ap.add_argument('--ganak-limit', default='?'); ap.add_argument('--proj', default=None)  # --ganak-limit: число или auto (по самому долгому времени в файлах Ganak)
ap.add_argument('--names', nargs=2, default=['A', 'B'])
ap.add_argument('--regress', default=None)  # R.csv (regress_all.py): потери / граница / замедления против ранее решённого
ap.add_argument('--limit', type=float, default=0)  # лимит прогона, с (для границы 0,8·T)
o = ap.parse_args()

def load_dir(d):
    """{counter: {id: row}} из папки с lisa.csv / integ.csv (или stand/wide/results внутри)."""
    if d == '-' or not d: return {}
    for sub in ('', 'stand/wide/results'):
        p = os.path.join(d, sub)
        if any(os.path.exists(os.path.join(p, f'{s}.csv')) for s in ('lisa', 'integ')):
            return {s: {r['id']: r for r in csv.DictReader(open(os.path.join(p, f'{s}.csv')))}
                    for s in ('lisa', 'integ') if os.path.exists(os.path.join(p, f'{s}.csv'))}
    sys.exit(f'нет lisa.csv/integ.csv в {d}')

def solved(runs):
    """{id: count} — решено хоть одним счётчиком; заодно расхождения Лиза≠Интеграция."""
    out, li = {}, []
    for s, d in runs.items():
        for k, r in d.items():
            if r['result'] == 'SOLVED':
                c = r['count'].strip()
                if k in out and out[k] != c: li.append(k)
                out.setdefault(k, c)
    return out, li

def stime(runs):
    """{id: время} — наименьшее время среди решивших счётчиков."""
    t = {}
    for d in runs.values():
        for k, r in d.items():
            if r['result'] == 'SOLVED':
                x = float(r['time_s']); t[k] = min(t.get(k, x), x)
    return t

def tasks(runs):
    fam = {}
    for d in runs.values():
        for k, r in d.items(): fam[k] = r.get('family', '?')
    return fam

refs = {}
for p in o.refs:
    for r in csv.DictReader(open(p)):
        if r.get('count', '').strip() and r.get('result', 'SOLVED') == 'SOLVED': refs.setdefault(r['id'], set()).add(r['count'].strip())
# эталоны и кандидаты «Гипотез» (ids/hyp_refs.csv, приказ 18.12 13:35): эталон — как эталон;
# кандидат — расхождение с нашим ответом = стоп и разбор (как неверный, своей строкой)
cands = {}
if o.hyp and os.path.exists(o.hyp):
    for r in csv.DictReader(open(o.hyp)):
        if r['status'].strip() == 'эталон': refs.setdefault(r['id'], set()).add(r['count'].strip())
        else: cands[r['id']] = r['count'].strip()
G = {}; gmax = 0.0
for p in o.ganak:
    if p != '-':
        for r in csv.DictReader(open(p)):
            gmax = max(gmax, float(r['time_s'] or 0))
            if r['result'] == 'SOLVED': G[r['id']] = (r['count'].strip(), float(r['time_s']))
if o.ganak_limit == 'auto': o.ganak_limit = str(int(round(gmax / 10.0) * 10)) if gmax else '?'
GL = float(o.ganak_limit) if o.ganak_limit.replace('.', '').isdigit() else 0.0
corr_tot = defaultdict(Counter)
proj = {r['short'] for r in csv.DictReader(open(o.proj))} if o.proj and os.path.exists(o.proj) else set()

parts = [('1042', 0), ('широкий', 1)]
A = {n: load_dir(o.a[i]) for n, i in parts}
B = {n: load_dir(o.b[i]) for n, i in parts} if o.b else None
na, nb = o.names

print(f"# Мера 2542: {na}" + (f" против {nb}" if B else ""))
print(f"\nПланка — Ganak из имеющихся прогонов при **{o.ganak_limit} с** (не равный лимит, если лимит прогонов другой). "
      f"Задачи с проекцией в заголовке ({len(proj)}) в сравнение с Ganak не входят.\n")
wrong_all = []
tot = Counter()
for name, _ in parts:
    ra = A[name]
    if not ra: continue
    sa, lia = solved(ra); fam = tasks(ra)
    sb, lib = solved(B[name]) if B and B[name] else ({}, [])
    if B and B[name]: fam.update(tasks(B[name]))
    ids = set(fam)
    # неверные
    wrong = []
    for lab, s in ((na, sa), (nb, sb)):
        for k, c in s.items():
            if k in refs and c not in refs[k]: wrong.append((k, lab, 'эталон'))
            elif k in G and k not in proj and G[k][0] != c: wrong.append((k, lab, 'Ganak'))
            if k in cands and c != cands[k]: wrong.append((k, lab, f'≠ кандидату Гипотез {cands[k]} — стоп и разбор'))
    both = [k for k in set(sa) & set(sb) if sa[k] != sb[k]]
    wrong += [(k, f'{na}≠{nb}', '') for k in both] + [(k, na, 'Лиза≠Интеграция') for k in lia] + [(k, nb, 'Лиза≠Интеграция') for k in lib]
    wrong_all += wrong
    g = {k for k in G if k in ids and k not in proj}
    hc = [k for k in set(sa) | set(sb) if k in cands]
    unver = [k for k in set(sa) | set(sb) if k not in refs and k not in G and k not in cands]
    print(f"## {name}: задач {len(ids)}")
    row = f"- **{na}: {len(sa)}**"
    if B and B[name]:
        row += f" · **{nb}: {len(sb)}** · {nb} сверх {na}: **{len(set(sb) - set(sa))}** · потери {nb} против {na}: **{len(set(sa) - set(sb))}** · вместе {len(set(sa) | set(sb))}"
    print(row)
    print(f"- Ganak@{o.ganak_limit}: {len(g)} · {na} сверх Ganak: {len(set(sa) - g)} · Ganak сверх {na}: {len(g - set(sa) - proj)}"
          + (f" · {nb} сверх Ganak: {len(set(sb) - g)} · Ganak сверх {nb}: {len(g - set(sb) - proj)}" if sb else ""))
    print(f"- **неверных/расхождений: {len(wrong)}** · без сверки (нет эталона и Ganak): {len(unver)}")
    if hc: print(f"- кандидаты «Гипотез»: решено нами {len(hc)}, совпало {sum(1 for k in hc if sa.get(k, sb.get(k)) == cands[k])}")
    # «Быстрый коридор» (решение 18.12): задачи, которые Ganak решает за ≤ 30 / ≤ 120 с — решаем ли мы и не медленнее ли ×2
    ta = stime(ra); tb = stime(B[name]) if B and B[name] else {}
    for L in (30, 120):
        if GL + 1e-9 < L: continue
        gl = {k for k in g if G[k][1] <= L}
        for lab, s_, t_ in ((na, sa, ta), (nb, sb, tb)):
            if lab == nb and not sb: continue
            miss = [k for k in gl if k not in s_]
            slow = [k for k in gl if k in s_ and t_[k] > 2 * G[k][1] and t_[k] - G[k][1] > 1.0]
            c = corr_tot[(L, lab)]; c['g'] += len(gl); c['miss'] += len(miss); c['slow'] += len(slow)
            print(f"- **быстрый коридор ≤ {L} с ({lab}):** у Ganak {len(gl)} · не решаем **{len(miss)}** · медленнее ×2 **{len(slow)}**"
                  + (f" (хуже всех: " + ", ".join(f"{k} {t_[k]:.1f}/{G[k][1]:.1f} с" for k in sorted(slow, key=lambda k: -t_[k] / max(G[k][1], 0.01))[:3]) + ")" if slow else ""))
    for k, lab, why in wrong[:20]: print(f"  - {k}: {lab} {why}")
    # по семействам
    byf = defaultdict(lambda: Counter())
    for k, f in fam.items():
        c = byf[f]; c['N'] += 1; c['A'] += k in sa; c['B'] += k in sb; c['G'] += k in g
        c['B+'] += (k in sb and k not in sa); c['B-'] += (k in sa and k not in sb)
    print(f"\n| семейство | N | {na} | " + (f"{nb} | {nb} сверх | потери | " if sb else "") + f"Ganak@{o.ganak_limit} |")
    print("|---|---|---|" + ("---|---|---|" if sb else "") + "---|")
    for f, c in sorted(byf.items(), key=lambda x: (-(x[1]['B+'] + x[1]['B-']), -x[1]['N'])):
        print(f"| {f} | {c['N']} | {c['A']} | " + (f"{c['B']} | {c['B+']} | {c['B-']} | " if sb else "") + f"{c['G']} |")
    print()
    tot['N'] += len(ids); tot['A'] += len(sa); tot['B'] += len(sb); tot['G'] += len(g)
if o.regress and os.path.exists(o.regress):
    R = {r['id']: (float(r['best_time']), r['count']) for r in csv.DictReader(open(o.regress))}
    allA = {}; tA = {}
    for name, _ in parts:
        if A[name]: s_, _l = solved(A[name]); allA.update(s_); tA.update(stime(A[name]))
    covered = [k for k in R if any(k in tasks(A[n]) for n, _ in parts if A[n])]
    T = o.limit or 0
    lost = [k for k in covered if k not in allA]
    bnd = [k for k in lost if T and R[k][0] > 0.8 * T]
    real = [k for k in lost if k not in bnd]
    slow = [k for k in covered if k in allA and R[k][0] >= 1.0 and tA[k] > 2 * R[k][0]]
    badR = [k for k in covered if k in allA and allA[k] != R[k][1]]
    print(f"\n## Ранее решённое (R, {len(R)} задач; в прогоне {len(covered)})")
    print(f"- **потери вне границы: {len(real)}** · на границе (> 0,8·T): {len(bnd)} · замедления ×2 (база ≥ 1 с): {len(slow)} · **число ≠ R: {len(badR)}**")
    for k in sorted(real)[:30]: print(f"  - ПОТЕРЯ {k} (было {R[k][0]:.1f} с)")
    for k in badR[:10]: print(f"  - ЧИСЛО ≠ R {k}")
    wrong_all += [(k, na, 'число ≠ R') for k in badR]
for (L, lab), c in sorted(corr_tot.items()):
    print(f"**Быстрый коридор ≤ {L} с, {lab}:** у Ganak {c['g']} · не решаем {c['miss']} · медленнее ×2 {c['slow']}  ")
print(f"## Всего (2542): {na} {tot['A']}" + (f" · {nb} {tot['B']}" if B else "") + f" · Ganak@{o.ganak_limit} {tot['G']} · неверных/расхождений {len(wrong_all)}")
sys.exit(1 if wrong_all else 0)
