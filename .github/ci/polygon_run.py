#!/usr/bin/env python3
"""Полигон, оси 1–3 (Главком 26.12 11:41; Сборщик): машина (ядра, память, придушенный процессор), срок, вид файла.

  python3 polygon_run.py --bin B --keys "K" --tasks a,b --root tasks --kinds same,safe,clauses --T 60,300
                         [--mem-gb 4] [--cores 1] [--slow 50] [--cg /sys/fs/cgroup/poly] --reshape R --out out.csv

Для каждой задачи и каждого T: сначала исходный файл (эталон этого прогона), затем каждый вид преобразования
(tools/reshape.py; «same» — без преобразования). Исход по правилу полигона: ВЕРНО · ОТКАЗ (вовремя) · МОЛЧАНИЕ (снят снаружи) ·
НЕВЕРНО · ПАДЕНИЕ · ПОСЛЕ_СРОКА · ОБОРВАН (нет строки s или формат сломан) · БЕЗ_ЭТАЛОНА (исходный не взят — число не сверить).
Чисел решений в таблицу не пишет: только исход, время, код, хеш (8 знаков) для сверки.
T = none — срок не передаётся (снятие через --stop с).
"""
import argparse, csv, hashlib, lzma, os, re, subprocess, tempfile, time

ap = argparse.ArgumentParser()
ap.add_argument('--bin'); ap.add_argument('--keys', default=''); ap.add_argument('--tasks'); ap.add_argument('--root', default='tasks')
ap.add_argument('--kinds', default='same'); ap.add_argument('--T', default='60'); ap.add_argument('--stop', type=float, default=300)
ap.add_argument('--mem-gb', type=float, default=0); ap.add_argument('--cores', default=''); ap.add_argument('--slow', type=int, default=0)
ap.add_argument('--cg', default=''); ap.add_argument('--reshape'); ap.add_argument('--out'); ap.add_argument('--seed', default='2612')   # список через запятую: каждый вид — с каждым зерном
a = ap.parse_args()

def task_path(i):
    y, _, n = i.split('/')
    return f"{a.root}/{y}/track1/{n if (y == '2026' or n.startswith('mc')) else f'mc{y}_track1_{n}'}.cnf.xz"   # короткий и длинный вид

def run(f, T):
    cmd = [a.bin, f] + ([] if T == 'none' else ['--time-limit', T]) + a.keys.split()
    if a.cores: cmd = ['taskset', '-c', a.cores] + cmd
    pre = ''
    if a.cg: pre = f'echo $$ > {a.cg}/cgroup.procs; '
    if a.mem_gb and not a.cg: pre += f'ulimit -v {int(a.mem_gb * 1024 * 1024)}; '
    stop = (a.stop if T == 'none' else float(T) + 10)
    t0 = time.time()
    p = subprocess.Popen(['bash', '-c', pre + 'exec "$@"', 'x'] + cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)
    try: out, _ = p.communicate(timeout=stop); killed = False
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, 9); out, _ = p.communicate(); killed = True
    dt = time.time() - t0
    try: os.killpg(p.pid, 9)
    except ProcessLookupError: pass
    o = out.decode('utf-8', 'replace')
    m = re.search(r'^c s exact arb int (\d+)\s*$', o, re.M); s = re.search(r'^s (SATISFIABLE|UNSATISFIABLE|UNKNOWN)\s*$', o, re.M)
    n = m.group(1) if m else ('0' if s and s.group(1) == 'UNSATISFIABLE' else None)
    return n, dt, p.returncode, killed, bool(s) or killed

def verdict(n, dt, rc, killed, fmt, ref, T):
    late = T != 'none' and dt - float(T) > 2
    if killed: return 'МОЛЧАНИЕ'
    if rc is not None and rc < 0: return 'ПАДЕНИЕ'
    if not fmt and n is None: return 'ОБОРВАН' if rc == 0 else 'ОТКАЗ'
    if n is not None and late: return 'ПОСЛЕ_СРОКА'
    if n is None: return 'ПОСЛЕ_СРОКА' if late else 'ОТКАЗ'
    if ref is None: return 'БЕЗ_ЭТАЛОНА'
    return 'ВЕРНО' if n == ref else 'НЕВЕРНО'

def scale(ref, fac):
    if ref is None: return None
    t = fac.split()
    if t[0] == 'value': return str(1 << int(t[2]))
    if t[1] == 'zero': return '0'
    if t[1] == 'pow2': return str(int(ref) << int(t[2]))
    return ref

W = csv.writer(open(a.out, 'w', newline='')); W.writerow(['id', 'T', 'kind', 'outcome', 'time_s', 'rc', 'hash8'])
tmp = tempfile.mkdtemp()
for i in [x.strip() for x in a.tasks.split(',') if x.strip()]:
    src = f'{tmp}/orig.cnf'; open(src, 'wb').write(lzma.open(task_path(i)).read())
    for T in a.T.split(','):
        n0, dt, rc, k, fmt = run(src, T); ref = n0
        W.writerow([i, T, 'исходный', verdict(n0, dt, rc, k, fmt, n0, T) if n0 is None else ('ПОСЛЕ_СРОКА' if T != 'none' and dt - float(T) > 2 else 'ВЕРНО*'), f'{dt:.1f}', rc, hashlib.sha256((os.environ.get('RESULT_SALT', '') + (n0 or '')).encode()).hexdigest()[:8]])
        for kind0 in a.kinds.split(','):
          for sd in (['-'] if kind0 == 'same' else a.seed.split(',')):
            kind = kind0 if sd == '-' or ',' not in a.seed else f'{kind0}#{sd}'
            if kind0 == 'same': f, fac = src, 'factor same'
            else:
                f = f'{tmp}/r.cnf'
                r = subprocess.run(['python3', a.reshape, src, f, '--kind', kind0.replace('+', ','), '--seed', sd], capture_output=True, text=True)
                if r.returncode: W.writerow([i, T, kind, 'НЕ_ПРИМЕНИМ', '', '', '']); continue
                fac = r.stdout.strip()
            n, dt, rc, k, fmt = run(f, T)
            exp = scale(ref, fac)
            if fac.startswith('value'): exp = scale('1', fac)
            v = verdict(n, dt, rc, k, fmt, exp, T)
            if kind.startswith('header') and v == 'ОТКАЗ': v = 'ОТКАЗ (допустим)'
            W.writerow([i, T, kind, v, f'{dt:.1f}', rc, hashlib.sha256((os.environ.get('RESULT_SALT', '') + (n or '')).encode()).hexdigest()[:8]])
print('готово', a.out)
