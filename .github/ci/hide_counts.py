#!/usr/bin/env python3
"""hide_counts.py [--cols count] F.csv ... — числа решений наружу не идут (Главком 27.12 00:27; Сборщик).
При RESULT_SALT в окружении: копия каждого файла шифруется ключом results_pub.pem (F.full.enc + F.full.key.enc;
вскрыть — MCC-2027, ветка stand/keys, open.sh), а в самом F столбцы --cols (по умолчанию count; compute — result,sum) → <имя>_h
(sha256(соль + значение)[:16]), log10 и stderr_tail убираются. Без секрета — ничего не делает (предупреждение)."""
import csv, hashlib, os, subprocess, sys, tempfile
csv.field_size_limit(10**9)
salt = os.environ.get('RESULT_SALT', '')
if not salt:
    print('::warning title=Числа::нет секрета RESULT_SALT — числа решений не скрыты'); sys.exit(0)
pub = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results_pub.pem')
H = lambda x: hashlib.sha256((salt + x).encode()).hexdigest()[:16] if x else ''
args = sys.argv[1:]; cols_h = ['count']; REF = {}
while args and args[0].startswith('--'):
    if args[0] == '--cols': cols_h = args[1].split(','); args = args[2:]
    elif args[0] == '--ref':   # ref_eq (27.12, запрос Контроля 2): эталон из MCC-2027 stand/refs, сверка до скрытия числа
        if os.path.exists(args[1]): REF = {r['id']: r['count'] for r in csv.DictReader(open(args[1], newline=''))}
        args = args[2:]
    else: break
def norm(i):
    try: y, t, n = i.split('/')
    except ValueError: return i
    return f'2026/{t}/{n.split("_")[-1]}' if y == '2026' else (i if n.startswith('mc') else f'{y}/{t}/mc{y}_{t}_{n}')
for f in args:
    if not os.path.exists(f): continue
    k = tempfile.mktemp()
    subprocess.run(['openssl', 'rand', '-hex', '-out', k, '32'], check=True)
    subprocess.run(['openssl', 'enc', '-aes-256-cbc', '-pbkdf2', '-salt', '-pass', f'file:{k}', '-in', f, '-out', f + '.full.enc'], check=True)
    subprocess.run(['openssl', 'pkeyutl', '-encrypt', '-pubin', '-inkey', pub, '-in', k, '-out', f + '.full.key.enc'], check=True)
    os.remove(k)
    rd = csv.DictReader(open(f, newline='')); rows = list(rd); cols = rd.fieldnames or []
    ren = {c: c + '_h' for c in cols_h}
    keep = [ren.get(c, c) for c in cols if c not in ('log10', 'stderr_tail')] + (['ref_eq'] if REF and 'count' in cols else [])
    if REF and 'count' in cols:
        for r in rows:
            n = r.get('count') or ('0' if r.get('status') == 'UNSAT' else '')
            ref = REF.get(norm(r.get('id', '')))
            r['ref_eq'] = '' if not n else ('нет эталона' if ref is None else ('да' if ref == n else 'НЕТ'))
    for r in rows:
        for a, b in ren.items():
            if a in r: r[b] = H(r.pop(a) or '')
    w = csv.DictWriter(open(f, 'w', newline=''), fieldnames=keep, extrasaction='ignore'); w.writeheader(); w.writerows(rows)
    print(f, 'числа скрыты')
