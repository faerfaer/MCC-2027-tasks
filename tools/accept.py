#!/usr/bin/env python3
"""Автоприёмка сдач acc2/* (Сборщик, 25.12; задание acc2/AUTO_ACCEPT_SPEC_2512.md, решение владельца 15:04).

Без состояния в памяти: каждое срабатывание смотрит ветки acc2/* в MCC-2027 и прогоны Stand с метками
  accbase-<база8>  — печать-база без ключа (один раз на печать),
  acc-<sha8>-off   — голова сдачи без ключа,  acc-<sha8>-on — с ключом из ACCEPT,  acc-<sha8>-shuf — с ключом, 20 задач, перемешано,
и делает созревший шаг: ставит недостающие прогоны (без дублей) или, когда все готовы, пишет итог в
results/accept-<sha8>/VERDICT.md и строку в results/accept-state/LOG.md. Робот не вливает и ничего не подтверждает.
Чисел решений в итог не пишет — только счётчики и короткие хеши.

ACCEPT в ветке сдачи (acc2/<задание>/ACCEPT, любой файл ACCEPT под acc2/): строки
  key: <ключи с>        base: seal/2512-02        gate: <команда>   (gate гоняет поток accept.yml, шаг «ворота»)
"""
import csv, hashlib, io, json, os, re, subprocess, sys, time
REPO = 'faerfaer/MCC-2027-tasks'; SRC = 'faerfaer/MCC-2027'
DRY = '--dry' in sys.argv
TOK = os.environ.get('MCC_READ', '')
IDS = [f'2026/track1/{i:03d}' for i in range(200)]          # регрессионная двухсотка: 200 задач 2026
SHUF_IDS = IDS[::10]                                        # 20 задач для перемешивания
T, MACH, SEED = '30', '6', '2512'
SOLVER = os.environ.get('ACC_SOLVER', 'integ')   # 26.12: всё — в integration27 (пакет ночи); lisa — ACC_SOLVER=lisa

def sh(*a, ok=False):
    r = subprocess.run(a, capture_output=True, text=True)
    if r.returncode and not ok: sys.exit(f'{a[:3]}: {r.stderr.strip()[:300]}')
    return r.stdout if r.returncode == 0 else ''
def gh(*a, ok=False): return sh('gh', 'api', *a, ok=ok)
def src_url(): return f'https://x-access-token:{TOK}@github.com/{SRC}' if TOK else f'https://github.com/{SRC}'
# 26.12: в потоке ветки MCC-2027 читаются через checkout (папка mcc, его доступ); ls-remote по URL с токеном давал «Repository not found»
MCCDIR = os.environ.get('ACC_MCC_DIR', 'mcc')
def lsr(pat):
    if os.path.isdir(f'{MCCDIR}/.git'): return sh('git', '-C', MCCDIR, 'ls-remote', 'origin', pat)
    return sh('git', 'ls-remote', src_url(), pat)

def heads():
    out = {}
    for line in lsr('refs/heads/acc2/*').splitlines():
        sha, ref = line.split('\t'); out[ref[len('refs/heads/'):]] = sha
    return out

def resolve(ref):
    for line in lsr(f'refs/heads/{ref}').splitlines(): return line.split('\t')[0]
    return ref if re.fullmatch(r'[0-9a-f]{40}', ref) else None

def latest_seal():
    seals = [l.split('refs/heads/')[1] for l in lsr('refs/heads/seal/*').splitlines()]
    return max(seals, key=lambda x: [int(t) if t.isdigit() else t for t in re.split(r'[/-]', x)]) if seals else 'seal/2512-02'

def from_latest(sha, seal):
    # 26.12: сдача должна содержать последнюю печать (behind_by > 0 — в ней нет коммитов печати)
    j = json.loads(gh(f'repos/{SRC}/compare/{seal}...{sha}', ok=True) or '{}')
    return None if not j else int(j.get('behind_by', 0)) == 0

def accept_file(sha, branch=''):
    d = f'/tmp/acc-{sha[:8]}'
    if not os.path.isdir(d):
        if os.path.isdir(f'{MCCDIR}/.git'):
            sh('git', '-C', MCCDIR, 'fetch', '-q', '--depth', '1', '--filter=blob:none', 'origin', sha); os.makedirs(d, exist_ok=True)
        else:
            sh('git', 'init', '-q', d); sh('git', '-C', d, 'fetch', '-q', '--depth', '1', '--filter=blob:none', src_url(), sha)
    R, REF = (MCCDIR, sha) if os.path.isdir(f'{MCCDIR}/.git') else (d, 'FETCH_HEAD')
    files = [f for f in sh('git', '-C', R, 'ls-tree', '-r', '--name-only', REF).splitlines()
             if f.startswith('acc2/') and f.endswith('/ACCEPT')]
    own = f'acc2/{branch[5:]}/ACCEPT' if branch.startswith('acc2/') else ''
    files = [f for f in files if f == own] or ([] if own else files)   # 26.12: только ACCEPT своей папки (раньше брался первый попавшийся — чужой ключ)
    cfg = {'key': os.environ.get('ACC_KEY', ''), 'base': os.environ.get('ACC_BASE', '') or latest_seal(), 'gate': [], 'file': files[0] if files else None}
    if files:
        for line in sh('git', '-C', R, 'show', f'{REF}:{files[0]}').splitlines():
            m = re.match(r'\s*(key|base|gate)\s*:\s*(.*\S)', line)
            if m:
                if m[1] == 'gate': cfg['gate'].append(m[2])
                else: cfg[m[1]] = m[2]
    return cfg

def runs():
    out = []
    for page in (1, 2, 3):
        j = json.loads(gh(f'repos/{REPO}/actions/workflows/stand.yml/runs?per_page=100&page={page}', ok=True) or '{}')
        out += j.get('workflow_runs', [])
        if len(j.get('workflow_runs', [])) < 100: break
    return out
def state(rs, label):
    f = [r for r in rs if [x.replace('[acc] ', '', 1) for x in (r.get('display_title') or '').split(' · ')[1:2]] == [label]]
    if not f: return 'none'
    return 'done' if all(r['status'] == 'completed' for r in f) else 'run'

def stand(label, ref, extra, ids, shuffle=''):
    inp = {'ref': ref, 'label': label, 'solvers': SOLVER, 'timeout': T, 'extra': extra, 'ids': ','.join(ids),
           'mem': '14', 'jobs': '2', 'machines': MACH, 'shuffle': shuffle, 'kind': 'acc'}   # 26.12: приёмка — kind=acc (очередь машин)
    print('ставлю', label, ref[:8], extra)
    if DRY: return
    a = ['-X', 'POST', f'repos/{REPO}/actions/workflows/stand.yml/dispatches', '-f', 'ref=main']
    for k, v in inp.items(): a += ['-f', f'inputs[{k}]={v}']
    gh(*a); time.sleep(3)

def res(label):
    br = f'results/stand-{label}'
    if subprocess.run(['git', 'fetch', '-q', '--depth', '1', 'origin', f'+refs/heads/{br}:refs/remotes/origin/{br}'],
                      capture_output=True).returncode: return None
    s = subprocess.run(['git', 'show', f'origin/{br}:{SOLVER}.csv'], capture_output=True, text=True)
    if s.returncode: return None
    rows = {r['id']: r for r in csv.DictReader(io.StringIO(s.stdout))}
    for r in rows.values():   # 26.12: при RESULT_SALT в таблице count_h вместо count — сверка равенства та же
        if 'count' not in r: r['count'] = r.get('count_h', '')
    return rows

def ok(r): return r and r.get('result') not in ('TIMEOUT', 'ERROR', 'MEMOUT', '', None) and (r.get('count') or '') != ''
def h(x): return hashlib.sha256(x.encode()).hexdigest()[:8]

def verdict(sha, branch, cfg, base, off, on, shuf, gates):
    L = []
    diff_off = [i for i in IDS if ok(base.get(i)) != ok(off.get(i)) or (ok(base.get(i)) and base[i]['count'] != off[i]['count'])]
    wrong = [i for i in IDS if ok(base.get(i)) and ok(on.get(i)) and base[i]['count'] != on[i]['count']]
    lost = [i for i in IDS if ok(base.get(i)) and not ok(on.get(i))]
    new = [i for i in IDS if not ok(base.get(i)) and ok(on.get(i))]
    slow = [i for i in IDS if ok(base.get(i)) and ok(on.get(i)) and float(on[i]['time_s'] or 0) > 1.5 * max(1.0, float(base[i]['time_s'] or 0))]
    shuf_bad = [i for i in SHUF_IDS if ok(on.get(i)) and ok(shuf.get(i)) and on[i]['count'] != shuf[i]['count']]
    shuf_lost = [i for i in SHUF_IDS if ok(on.get(i)) and not ok(shuf.get(i))]
    yes = lambda b: 'да' if b else 'НЕТ'
    L.append(f'# АВТОПРИЁМКА {sha[:8]} ({branch})\n')
    L.append(f'- ACCEPT: {cfg["file"] or "НЕТ ФАЙЛА ACCEPT"}; ключ: `{cfg["key"] or "—"}`; база: {cfg["base"]}')
    fr = cfg.get('fresh')
    L.append(f'- от последней печати: {"да" if fr else ("НЕТ — ветка сделана не от последней печати, пересадить" if fr is False else "не проверено")}')
    L.append(f'- сборка: {yes(off is not None and len(off) > 0)} (прогон acc-{sha[:8]}-off)')
    L.append(f'- ворота: {gates}')
    L.append(f'- ключ выкл = печать: {yes(not diff_off)} (отличий {len(diff_off)}: {" ".join(x[-3:] for x in diff_off[:30])})')
    L.append(f'- с ключом: неверных против печати {len(wrong)} {" ".join(x[-3:] for x in wrong)}; потери {len(lost)} {" ".join(x[-3:] for x in lost[:30])}; '
             f'новые {len(new)} {" ".join(x[-3:] for x in new[:30])}; медленнее ×1,5 {len(slow)} {" ".join(x[-3:] for x in slow[:30])}')
    L.append(f'- перемешивание (20 задач, зерно {SEED}): число то же — {yes(not shuf_bad)} (расхождений {len(shuf_bad)}, потерь {len(shuf_lost)})')
    L.append(f'- взято: печать {sum(ok(base.get(i)) for i in IDS)}, выкл {sum(ok(off.get(i)) for i in IDS)}, с ключом {sum(ok(on.get(i)) for i in IDS)} из 200 при {T} с')
    L.append(f'- хеш ответов с ключом: {h("".join(on[i]["count"] for i in IDS if ok(on.get(i))))}')
    L.append('\n«Да» по всем пунктам значит только: можно звать Решателя и Контроля. Неверные — против печати, не реестра (реестр закрыт).')
    allyes = not diff_off and not wrong and not shuf_bad and off is not None
    return '\n'.join(L), ('ДА' if allyes else 'НЕТ'), len(wrong)

def push_verdict(sha, text, line):
    if DRY: print(text); return
    d = f'/tmp/v-{sha[:8]}'; sh('rm', '-rf', d); sh('git', 'init', '-q', d)
    open(f'{d}/VERDICT.md', 'w').write(text + '\n')
    url = f'https://x-access-token:{os.environ["GH_TOKEN"]}@github.com/{REPO}'
    g = ['git', '-C', d, '-c', 'user.name=accept-bot', '-c', 'user.email=accept@mcc27']
    sh(*g, 'add', '-A'); sh(*g, 'commit', '-qm', f'accept {sha[:8]}'); sh(*g, 'push', '-qf', url, f'HEAD:refs/heads/results/accept-{sha[:8]}')
    st = '/tmp/acc-state'; sh('rm', '-rf', st)
    if subprocess.run(['git', 'clone', '-q', '--depth', '1', '-b', 'results/accept-state', url, st], capture_output=True).returncode:
        sh('git', 'init', '-q', st); sh('git', '-C', st, 'checkout', '-q', '-b', 'results/accept-state')
    open(f'{st}/LOG.md', 'a').write(line + '\n')
    g = ['git', '-C', st, '-c', 'user.name=accept-bot', '-c', 'user.email=accept@mcc27']
    sh(*g, 'add', '-A'); sh(*g, 'commit', '-qm', f'accept {sha[:8]}'); sh(*g, 'push', '-q', url, 'HEAD:refs/heads/results/accept-state')

def done_set():
    s = subprocess.run(['git', 'ls-remote', 'origin', 'refs/heads/results/accept-*'], capture_output=True, text=True).stdout
    return {l.split('results/accept-')[1] for l in s.splitlines() if 'accept-state' not in l}

def main():
    only = [a for a in sys.argv[1:] if not a.startswith('--')]
    rs = runs(); finished = done_set()
    for branch, sha in sorted(heads().items()):
        if only and branch not in only and sha[:8] not in only: continue
        if sha[:8] in finished and not only: continue
        cfg = accept_file(sha, branch); b = resolve(cfg['base'])
        cfg['fresh'] = from_latest(sha, latest_seal())
        if not b: print(branch, 'база не найдена:', cfg['base']); continue
        L = {'base': f'accbase-{b[:8]}', 'off': f'acc-{sha[:8]}-off', 'on': f'acc-{sha[:8]}-on', 'shuf': f'acc-{sha[:8]}-shuf'}
        plan = {'base': (b, '', IDS, ''), 'off': (sha, '', IDS, ''), 'on': (sha, cfg['key'], IDS, ''), 'shuf': (sha, cfg['key'], SHUF_IDS, SEED)}
        st = {k: state(rs, v) for k, v in L.items()}
        for k, s in st.items():
            if s == 'none': stand(L[k], *plan[k])
        if any(s != 'done' for s in st.values()): print(branch, sha[:8], st); continue
        R = {k: res(v) for k, v in L.items()}
        if R['base'] is None or R['on'] is None: print(branch, 'нет результатов', {k: v is None for k, v in R.items()}); continue
        gates = open(f'/tmp/gates-{sha[:8]}').read().strip() if os.path.exists(f'/tmp/gates-{sha[:8]}') else 'не гонялись (шаг «ворота» потока accept.yml)'
        text, v, w = verdict(sha, branch, cfg, R['base'], R['off'] or {}, R['on'], R['shuf'] or {}, gates)
        push_verdict(sha, text, f'{time.strftime("%d.%m %H:%M")} {branch} {sha[:8]}: {v} (неверных {w}) — results/accept-{sha[:8]}')
        print(text)

if __name__ == '__main__':
    main()
