"""Память по дереву процессов (свод v3, П6; INFRA_REVIEW_SVOD2 п. 3.5): запуск команды в своей подгруппе cgroup v2.
python3 cgrun.py --mem-mb M --peaks FILE --tag TAG -- команда …
- подгруппа /sys/fs/cgroup/stand/<pid>: memory.max = M МиБ на всё дерево процессов, swap 0;
- по окончании в FILE дописывается строка: TAG <пик МиБ> <oom_kill> <код>;
- при превышении ядро снимает только эту группу (код 137) — для стенда это отказ по памяти (CRASH/MEM), а не падение шага.
Подготовка шага (один раз, см. stand.yml): /sys/fs/cgroup/stand с контроллерами memory+pids, отдан пользователю шага,
сам шаг перенесён в лист stand/base (правило «нет процессов во внутренних узлах»).
Если cgroup недоступна — команда выполняется как есть, пик = -1 (стенд не падает)."""
import os, sys, time

args = sys.argv[1:]
mem, peaks, tag = 0, None, ''
while args and args[0] != '--':
    k = args.pop(0)
    if k == '--mem-mb': mem = int(float(args.pop(0)))
    elif k == '--peaks': peaks = args.pop(0)
    elif k == '--tag': tag = args.pop(0)
    elif k == '--env-cmd':   # команда — шаблон из CGRUN_CMD, @FILE@ → --tag (для run.py: его --cmd идёт через sh -c)
        import shlex
        args = ['--', '/bin/sh', '-c', os.environ['CGRUN_CMD'].replace('@FILE@', shlex.quote(tag))]
        break
args = args[1:] if args else []
ROOT = '/sys/fs/cgroup/stand'
G = f'{ROOT}/t{os.getpid()}'
ok = False
try:
    os.mkdir(G)
    if mem: open(f'{G}/memory.max', 'w').write(str(mem << 20))
    try: open(f'{G}/memory.swap.max', 'w').write('0')
    except OSError: pass
    # как у судьи (runsolver снимает всё дерево): при превышении снимается вся группа, а не самый большой процесс
    if os.environ.get('CGRUN_GROUP_KILL', '1') == '1':
        try: open(f'{G}/memory.oom.group', 'w').write('1')
        except OSError: pass
    ok = True
except OSError:
    ok = False

pid = os.fork()
if pid == 0:
    if ok:
        try: open(f'{G}/cgroup.procs', 'w').write(str(os.getpid()))
        except OSError: pass
    os.execvp(args[0], args)
_, st = os.waitpid(pid, 0)
rc = os.waitstatus_to_exitcode(st)
rc = 128 + (-rc) if rc < 0 else rc
peak, oom = -1, 0
if ok:
    try: peak = int(open(f'{G}/memory.peak').read()) >> 20
    except OSError: pass
    try:
        ev = dict(l.split() for l in open(f'{G}/memory.events'))
        oom = int(ev.get('oom_kill', 0))
    except OSError: pass
    for _ in range(50):
        try: os.rmdir(G); break
        except OSError: time.sleep(0.05)
if peaks:
    with open(peaks, 'a') as f: f.write(f'{tag}\t{peak}\t{oom}\t{rc}\n')
if oom: sys.stderr.write(f'c stat cgroup oom_kill=1 peak_mb={peak} limit_mb={mem}\n')
sys.exit(rc)
