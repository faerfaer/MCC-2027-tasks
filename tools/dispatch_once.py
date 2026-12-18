#!/usr/bin/env python3
"""Запуск потока без дубля (Инфраструктура, 18.12; ADDAMS/STAND_THROUGHPUT_1812.md, п. А3).

  python3 tools/dispatch_once.py regress.yml ref=int/plan-B2 static=0
  python3 tools/dispatch_once.py stand.yml ref=main label=x solvers=lisa,integ timeout=30 --dry

Собирает имя прогона из run-name потока (входы, которых нет в командной строке, — по умолчанию),
ищет прогоны этого потока в очереди и в работе с тем же именем и, если такой есть, НЕ ставит второй.
Чужие прогоны не отменяет (правило 8). Нужен gh с правом actions:write.
"""
import json, re, subprocess, sys
import yaml

REPO = 'faerfaer/MCC-2027-tasks'


def gh(*a):
    r = subprocess.run(['gh', 'api', *a], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f'gh api {" ".join(a)}: {r.stderr.strip()}')
    return r.stdout


def main():
    args = [a for a in sys.argv[1:] if a != '--dry']
    dry = '--dry' in sys.argv
    if not args:
        sys.exit(__doc__)
    wf, kv = args[0], dict(a.split('=', 1) for a in args[1:])
    y = yaml.safe_load(open(f'.github/workflows/{wf}'))
    on = y.get('on', y.get(True))
    spec = on['workflow_dispatch']['inputs']
    bad = [k for k in kv if k not in spec]
    if bad:
        sys.exit(f'нет таких входов у {wf}: {bad}')
    vals = {k: str(v.get('default', '')) for k, v in spec.items()}
    vals.update(kv)
    tmpl = y.get('run-name')
    if not tmpl:
        sys.exit(f'у {wf} нет run-name — дубль не распознать')
    title = re.sub(r'\$\{\{\s*inputs\.(\w+)\s*\}\}', lambda m: vals.get(m.group(1), ''), tmpl)
    for st in ('queued', 'in_progress', 'waiting', 'pending'):
        runs = json.loads(gh(f'repos/{REPO}/actions/workflows/{wf}/runs?status={st}&per_page=100'))['workflow_runs']
        for r in runs:
            if r.get('display_title', '').strip() == title.strip():
                print(f'уже есть: прогон {r["id"]} ({st}) «{title}» — второй не ставлю')
                return
    if dry:
        print(f'дубля нет, поставил бы: «{title}»')
        return
    a = ['-X', 'POST', f'repos/{REPO}/actions/workflows/{wf}/dispatches', '-f', 'ref=main']
    for k, v in kv.items():
        a += ['-f', f'inputs[{k}]={v}']
    gh(*a)
    print(f'поставлен: «{title}»')


if __name__ == '__main__':
    main()
