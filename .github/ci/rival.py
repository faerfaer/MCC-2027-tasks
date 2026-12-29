#!/usr/bin/env python3
"""rival.py СЧЁТЧИК команда… — вывод соперника о его механизмах в журнал стенда (шаг 1 «Знать», Ядро-Сборка 29.12).
stdout команды идёт дальше без изменений (по нему прогонщик берёт ответ). Строки БЕЛОГО СПИСКА повторяются в stderr как
«c stat rival СЧЁТЧИК …» и попадают в открытый stats_*.tsv. Числа решений туда не идут: списка запретов мало (Ganak печатает
«intermediate count»), поэтому берётся только названное ниже, и любая цепочка из 16 и больше цифр режется.
По каждому показателю остаётся последняя строка; при сроке (TERM) печатается то, что успело накопиться."""
import re, signal, subprocess, sys, threading

KEEP = {
    'ganak': [r'\[td\] (final TD|soft width|indep vars|decompose time)', r'CNF projection set size', r'\[arjun\] simplification finished',
              r'(total time so far|count time|decisions K|conflicts  |sat call/|zero branch SAT|tot restarts|comps recordK|br splitsK|br avg sup'
              r'|br cache-hit|br td obeyed|Mem used|cache entries K|MB cache|cache K |cache miss rate|avg hit/store)'],
    'd4': [r'\[PREPROCESSED INPUT\] Number of (variables|clauses|literals):', r'Tree width', r'\[PARTIAL ORDER TREE DECOMP\]', r'\[FLOW-CUTTER\] Elapsed',
           r'Number of (recursive call|split formula|decision|positive hit|negative hit)', r'Final time', r'^c \|\s+time\|', r'^c \|\s*[0-9]'],
    'sstd': [r'^c o (PP|Preprocessed|Primal edges|tw finish|width|Now solving|variables|clauses|COEF|Maximum cache|decisions|conflicts|bytes cache size'
             r'|cache|avg\. variable|Solved in)'],
}
KEEP['ganakp1'] = KEEP['ganak']


def main():
    name, cmd = sys.argv[1], sys.argv[2:]
    pats = [re.compile(p) for p in KEEP.get(name, [])]
    last, lock, done = {}, threading.RLock(), [False]

    def flush():
        with lock:
            if done[0]:
                return
            done[0] = True
            for v in last.values():
                sys.stderr.write(f'c stat rival {name} {v}\n')
            sys.stderr.flush()

    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True, errors='replace', bufsize=1)

    def late():          # соперник не ушёл по TERM: отдать накопленное раньше, чем прогонщик пришлёт KILL
        flush()
        try:
            p.kill()
        except Exception:
            pass

    def term(*_):
        try:
            p.terminate()
        except Exception:
            pass
        t = threading.Timer(3, late)
        t.daemon = True
        t.start()

    signal.signal(signal.SIGTERM, term)
    signal.signal(signal.SIGINT, term)
    for line in p.stdout:
        sys.stdout.write(line)
        if line.startswith(('s ', 'c s ')):
            continue
        t = re.sub(r'\x1b\[[0-9;]*m', '', line).strip().replace('\t', ' ')
        for q in pats:
            m = q.search(t)
            if m:
                with lock:
                    last[q.pattern, re.sub(r'[0-9.]+', '', m.group(0))] = re.sub(r'[0-9]{16,}', '#', re.sub(r'\s+', ' ', t))[:220]
                break
    sys.stdout.flush()
    rc = p.wait()
    flush()
    return 128 - rc if rc < 0 else rc


if __name__ == '__main__':
    sys.exit(main())
