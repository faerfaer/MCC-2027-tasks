# shuffle_shard.py SEED SHARD.csv ROOT — перемешать задачи части на месте (Стратегия А2, Сборщик 25.12).
# Зерно задачи = sha256(SEED + id) — одинаково у всех счётчиков прогона (Лиза и соперники видят одну формулу).
# Перенумерация переменных, перестановка литералов и клауз; знаки не меняются. Число решений сохраняется.
import csv, hashlib, os, subprocess, sys
seed, shard, root = sys.argv[1], sys.argv[2], sys.argv[3]
here = os.path.dirname(os.path.abspath(__file__)); exe = '/tmp/shuffle'
subprocess.run(['gcc', '-O2', '-o', exe, os.path.join(here, 'shuffle.c')], check=True)
n = 0
for r in csv.DictReader(open(shard)):
    year, track, name = r['id'].split('/')
    cands = [f'{year}/{track}/{name}.cnf.xz', f'{year}/{track}/{name}.cnf', f'{year}/{track}/mc{year}_{track}_{name[-3:]}.cnf.xz']
    p = next((os.path.join(root, c) for c in cands if os.path.exists(os.path.join(root, c))), None)
    if not p: print(f'::warning title=Перемешивание::{r["id"]} — файла нет, пропуск'); continue
    s = str(int(hashlib.sha256((seed + '|' + r['id']).encode()).hexdigest()[:15], 16))
    raw = '/tmp/shuf_in.cnf'; out = '/tmp/shuf_out.cnf'
    if p.endswith('.xz'): subprocess.run(f'xz -dc "{p}" > {raw}', shell=True, check=True)
    else: subprocess.run(['cp', p, raw], check=True)
    subprocess.run([exe, raw, out, s], check=True)
    if p.endswith('.xz'): subprocess.run(f'xz -1 -T0 -c {out} > "{p}"', shell=True, check=True)
    else: subprocess.run(['cp', out, p], check=True)
    n += 1
for f in ('/tmp/shuf_in.cnf', '/tmp/shuf_out.cnf'):
    if os.path.exists(f): os.remove(f)
print(f'перемешано {n} задач (зерно {seed})')
