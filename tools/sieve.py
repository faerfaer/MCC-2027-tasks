#!/usr/bin/env python3
"""Сито без чата (Главком, 24.12; слово владельца 11:27 — оркестровку отдать машинам).

Запускается потоком Sieve (после каждого Stand/Exam и по часам). Читает tools/sieve_plan.json и делает
ровно один следующий шаг, если он созрел; уже поставленное не ставит второй раз (ищет прогон по имени).

Шаги корпуса (plan["corpus"]):
  1. stage1: прогоны Stand с метками stage1 (стоп ~180 с при заявленных 3600). Недостающие ставит, только
     когда нет Exam в очереди/работе и наступило not_before (экзамен первым).
  2. stage2: когда все stage1 закончены — невзятые (result != SOLVED) на 3600 с, по per_part задач на машину.
  3. rivals: когда все stage2 закончены — остаток (не взято и на 3600) Ganak и d4 на 3600 с; задачи, где у
     соперников уже есть часовой ответ (ветки rivals_known), не повторяет.
  4. summary: когда rivals закончены — таблица по семействам в ветку results/sieve-<name> (summary.md,
     residue.csv без чисел).
Экзамен (plan["exam"]): когда проход 1 с меткой label закончен, а прохода 2 нет — ставит проход 2.
Никогда не отменяет чужие прогоны. --dry — только напечатать, что сделал бы.
"""
import csv, io, json, os, re, subprocess, sys, time
from datetime import datetime, timezone

REPO = 'faerfaer/MCC-2027-tasks'
DRY = '--dry' in sys.argv
csv.field_size_limit(10**9)


def gh(*a, ok_fail=False):
    r = subprocess.run(['gh', 'api', *a], capture_output=True, text=True)
    if r.returncode and not ok_fail:
        sys.exit(f'gh api {a[:3]}: {r.stderr.strip()[:300]}')
    return r.stdout if r.returncode == 0 else ''


def runs(wf):
    out = []
    for page in (1, 2, 3):
        j = json.loads(gh(f'repos/{REPO}/actions/workflows/{wf}/runs?per_page=100&page={page}') or '{}')
        out += j.get('workflow_runs', [])
        if len(j.get('workflow_runs', [])) < 100:
            break
    return out


def find(rs, label):
    """Прогон Stand/Exam с этой меткой: «Stand · <label> · …» или «Exam · <label> · …»."""
    return [r for r in rs if (r.get('display_title') or '').split(' · ')[1:2] == [label]]


def done(rs, label):
    f = find(rs, label)
    return bool(f) and all(r['status'] == 'completed' for r in f)


def results(branch, fname):
    r = subprocess.run(['git', 'fetch', '-q', '--depth', '1', 'origin', f'+refs/heads/{branch}:refs/remotes/origin/{branch}'],
                       capture_output=True, text=True)
    if r.returncode:
        return None
    s = subprocess.run(['git', 'show', f'origin/{branch}:{fname}'], capture_output=True, text=True)
    return list(csv.DictReader(io.StringIO(s.stdout))) if s.returncode == 0 else None


def dispatch(wf, inputs):
    print('ставлю', wf, inputs.get('label'), {k: (v if len(v) < 80 else v[:80] + '…') for k, v in inputs.items()})
    if DRY:
        return
    a = ['-X', 'POST', f'repos/{REPO}/actions/workflows/{wf}/dispatches', '-f', 'ref=main']
    for k, v in inputs.items():
        a += ['-f', f'inputs[{k}]={v}']
    gh(*a)
    time.sleep(3)


def stand(c, label, ids, timeout, solvers, machines):
    dispatch('stand.yml', {'ref': c['ref'], 'label': label, 'solvers': solvers, 'timeout': str(timeout),
                           'extra': c['extra'], 'ids': ','.join(ids), 'mem': '14', 'cgroup': '1', 'jobs': '1',
                           'machines': str(machines)})


def chunks(ids, per_run):
    return [ids[i:i + per_run] for i in range(0, len(ids), per_run)]


def corpus(c, srs, ers):
    name = c['name']
    # 1. stage1
    missing = [s for s in c['stage1'] if not find(srs, s['label'])]
    exam_busy = any(r['status'] != 'completed' and '· проход 1 ·' in (r.get('display_title') or '') for r in ers)
    if missing:
        nb = datetime.fromisoformat(c['not_before'].replace('Z', '+00:00'))
        if exam_busy or datetime.now(timezone.utc) < nb:
            print('stage1: жду (экзамен в работе или рано)'); return
        for s in missing:
            stand(c, s['label'], s['ids'].split(','), c['timeout1'], 'integ', c['machines'])
        return
    if not all(done(srs, s['label']) for s in c['stage1']):
        print('stage1: идёт'); return
    rows = {}
    for s in c['stage1']:
        rs = results(f"results/stand-{s['label']}", 'integ.csv')
        if rs is None:
            print('stage1: нет итога', s['label']); return
        for r in rs:
            rows[r['id']] = r
    left = sorted(i for i, r in rows.items() if r['result'] != 'SOLVED')
    # 2. stage2
    per_run = c['per_part'] * c['machines']
    s2 = [f'{name}H{k}' for k in range(len(chunks(left, per_run)))]
    if not s2:
        print('stage2: пусто')
    elif not find(srs, s2[0]):
        for lab, part in zip(s2, chunks(left, per_run)):
            stand(c, lab, part, c['timeout2'], 'integ', c['machines'])
        return
    if not all(done(srs, l) for l in s2):
        print('stage2: идёт'); return
    for l in s2:
        rs = results(f'results/stand-{l}', 'integ.csv')
        if rs is None:
            print('stage2: нет итога', l); return
        for r in rs:
            if r['result'] == 'SOLVED' or rows.get(r['id'], {}).get('result') != 'SOLVED':
                rows[r['id']] = dict(r, stage='3600')
    resid = sorted(i for i, r in rows.items() if r['result'] != 'SOLVED')
    # 3. соперники на остатке
    known = {}
    for b in c.get('rivals_known', []):
        for f in ('ganak.csv', 'd4.csv'):
            for r in results(f'results/stand-{b}', f) or []:
                if r.get('result') == 'SOLVED':
                    known.setdefault(r['id'], set()).add(f[:-4])
                else:
                    known.setdefault(r['id'], set())
    todo = [i for i in resid if i not in known]
    per_run_r = c['per_part'] * (c['machines'] // 2) if c['machines'] >= 2 else c['per_part']
    rl = [f'{name}R{k}' for k in range(len(chunks(todo, per_run_r)))]
    if rl and not find(srs, rl[0]):
        for lab, part in zip(rl, chunks(todo, per_run_r)):
            stand(c, lab, part, c['timeout2'], 'ganak,d4', c['machines'])
        return
    if not all(done(srs, l) for l in rl):
        print('rivals: идёт'); return
    riv = {i: set(v) for i, v in known.items()}
    for l in rl:
        for f in ('ganak.csv', 'd4.csv'):
            for r in results(f'results/stand-{l}', f) or []:
                riv.setdefault(r['id'], set())
                if r.get('result') == 'SOLVED':
                    riv[r['id']].add(f[:-4])
    # 4. итог
    br = f'results/sieve-{name}'
    if subprocess.run(['git', 'ls-remote', '--exit-code', 'origin', f'refs/heads/{br}'], capture_output=True).returncode == 0:
        print('итог уже есть:', br); return
    fam = {}
    for i, r in rows.items():
        f = r.get('family') or '?'
        t = fam.setdefault(f, [0, 0, 0, 0, 0])
        t[0] += 1
        if r['result'] == 'SOLVED':
            t[1 if r.get('stage') != '3600' else 2] += 1
        elif riv.get(i):
            t[3] += 1
        else:
            t[4] += 1
    tot = [sum(v[k] for v in fam.values()) for k in range(5)]
    md = [f'# Сито «{name}» — {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC', '',
          f'Сборка {c["ref"]}, заявлено 3600 с; шаг 1 — стоп {c["timeout1"]} с, шаг 2 — {c["timeout2"]} с; соперники Ganak, d4 на остатке.', '',
          '| семейство | всего | мы ≤ шаг 1 | мы на часе | берут они, не мы | никто |', '|---|---|---|---|---|---|']
    for f in sorted(fam, key=lambda f: -(fam[f][3] + fam[f][4])):
        md.append(f'| {f} | ' + ' | '.join(map(str, fam[f])) + ' |')
    md.append('| **всего** | ' + ' | '.join(f'**{x}**' for x in tot) + ' |')
    res = io.StringIO()
    w = csv.writer(res)
    w.writerow(['id', 'family', 'status', 'rivals'])
    for i in resid:
        w.writerow([i, rows[i].get('family', ''), 'they' if riv.get(i) else 'nobody', '+'.join(sorted(riv.get(i, [])))])
    print('\n'.join(md))
    if DRY:
        return
    subprocess.run(['git', 'checkout', '-q', '--orphan', 'sieve-out'], check=True)
    subprocess.run(['git', 'rm', '-rqf', '--cached', '.'], check=True)
    open('summary.md', 'w').write('\n'.join(md) + '\n')
    open('residue.csv', 'w').write(res.getvalue())
    subprocess.run(['git', 'add', 'summary.md', 'residue.csv'], check=True)
    subprocess.run(['git', '-c', 'user.name=sieve', '-c', 'user.email=sieve@mcc27', 'commit', '-qm', f'sieve {name}'], check=True)
    subprocess.run(['git', 'push', '-q', 'origin', f'HEAD:refs/heads/{br}'], check=True)
    print('итог записан:', br)


def exam(e, ers):
    p1 = [r for r in find(ers, e['label']) if '· проход 1 ·' in r['display_title']]
    if not p1:
        print('экзамен: прохода 1 нет'); return
    r1 = max(p1, key=lambda r: r['id'])
    if r1['status'] != 'completed':
        print('экзамен: проход 1 идёт'); return
    if r1.get('conclusion') != 'success':
        print('экзамен: проход 1 не success — проход 2 не ставлю'); return
    lab2 = e['label'] + '-p2'
    if find(ers, lab2):
        print('экзамен: проход 2 уже есть'); return
    m = re.search(r'([0-9a-f]{40})\s*$', r1['display_title'])
    if not m:
        print('экзамен: не нашёл ref в имени прохода 1'); return
    dispatch('exam.yml', {'label': lab2, 'ref': m.group(1), 'pass': '2', 'from_run': str(r1['id']),
                          'list': e['list'], 'solvers': e['solvers'], 'stop': '3600', 'declared': '3600',
                          'extra': e['extra'], 'mem': '14', 'per_machine': '4', 'max_parallel': str(e['max_parallel'])})


def main():
    plan = json.load(open('tools/sieve_plan.json'))
    srs, ers = runs('stand.yml'), runs('exam.yml')
    if plan.get('exam'):
        exam(plan['exam'], ers)
    for c in plan.get('corpus', []):
        corpus(c, srs, ers)


if __name__ == '__main__':
    main()
