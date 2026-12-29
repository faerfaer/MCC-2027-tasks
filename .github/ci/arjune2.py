#!/usr/bin/env python3
"""arjune2.py GANAK SWAP.PY ENGINE2 ФАЙЛ СРОК [ключи ядра…] — опыт «обмен предобработками» (шаг 1, слово владельца 29.12 16:11).
ТОЛЬКО ИЗМЕРИТЕЛЬ, ОДИН ОПЫТ: формула после предобработки Ganak → наше ядро; число = счёт × множитель (swap.py Ядро-Контроля).
После опыта счётчик из стенда убирается. Формулы — только во временной папке, стираются всегда; в журнал и выгрузку не попадают.
Ganak останавливается, как только дописал файл («c MUST MULTIPLY BY»): считать ему нечего.
Три времени — раздельно, строкой «c stat swap …»: предобработка Ganak, swap.py, наше ядро. Любое сомнение — «s UNKNOWN», не число."""
import os, re, shutil, signal, subprocess, sys, tempfile, time

sys.set_int_max_str_digits(0) if hasattr(sys, 'set_int_max_str_digits') else None
MARK = b'c MUST MULTIPLY BY'
child = [None]
state = {'stage': 'ganak', 'ganak': 0.0, 'swap': 0.0, 'e2': 0.0, 't': time.monotonic(), 'size': ''}


def report(end):
    now = time.monotonic() - state['t']
    t = {k: state[k] for k in ('ganak', 'swap', 'e2')}
    if end == 'signal' and state['stage'] in t:
        t[state['stage']] = now
    sys.stderr.write(f"c stat swap end {end} stage {state['stage']} ganak_prep {t['ganak']:.2f} swap {t['swap']:.2f} e2 {t['e2']:.2f} {state['size']}\n")
    sys.stderr.flush()


def stop(p, grace=4):
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(grace)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()


def refuse(why):
    report('refuse')
    print(f'c arjune2: no answer ({why})\ns UNKNOWN')
    return 2


def marked(path):
    try:
        with open(path, 'rb') as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - (1 << 20)))       # множитель бывает длинным; строка — в конце файла
            t = f.read()
    except OSError:
        return False
    i = t.rfind(MARK)
    return i >= 0 and t[i:].count(b'\n') >= 1


def begin(stage):
    state['stage'], state['t'] = stage, time.monotonic()


def main():
    ganak, swap, e2, src, limit = sys.argv[1:5] + [float(sys.argv[5])]
    keys = sys.argv[6:]
    t0 = time.monotonic()
    w = tempfile.mkdtemp(prefix='arjune2.')

    def term(*_):
        stop(child[0], 3)
        report('signal')
        shutil.rmtree(w, ignore_errors=True)
        os._exit(143)
    signal.signal(signal.SIGTERM, term)
    signal.signal(signal.SIGINT, term)
    try:
        g, o = os.path.join(w, 'g.cnf'), os.path.join(w, 'o.cnf')
        begin('ganak')
        p = child[0] = subprocess.Popen([ganak, '--prob', '0', '--arjundebugcnf', g, src], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        while not marked(g):
            if p.poll() is not None:
                if marked(g):
                    break
                state['ganak'] = time.monotonic() - state['t']
                return refuse(f'ganak ended with code {p.returncode} before its formula')
            if time.monotonic() - t0 > limit - 20:
                state['ganak'] = time.monotonic() - state['t']
                stop(p)
                return refuse('ganak preprocessing: time')
            time.sleep(0.05)
        state['ganak'] = time.monotonic() - state['t']
        stop(p)
        begin('swap')
        p = child[0] = subprocess.Popen([sys.executable, swap, 'from-ganak', g, o], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        try:
            out = p.communicate(timeout=max(1.0, limit - 20 - (time.monotonic() - t0)))[0].split()
        except subprocess.TimeoutExpired:
            stop(p)
            out = []
        state['swap'] = time.monotonic() - state['t']
        if p.returncode != 0 or len(out) != 7:
            return refuse('swap.py refused')
        n, m, show, outside, mult, removed = int(out[0]), int(out[1]), out[2], out[3], int(out[4]), out[5]
        state['size'] = f'n {n} m {m} show {show} outside {outside} removed {removed}'     # множителя в журнале нет: это часть числа
        if n == 0:
            count = 1
        else:
            begin('e2')
            left = max(1, int(limit - (time.monotonic() - t0)))
            p = child[0] = subprocess.Popen([e2, o] + keys + ['--time-limit', str(left)], stdout=subprocess.PIPE, text=True)   # stderr ядра — как есть
            txt = p.communicate()[0]
            state['e2'] = time.monotonic() - state['t']
            if p.returncode != 0:
                return refuse('engine2: no answer')
            r = re.findall(r'^c s exact arb int (\d+)\s*$', txt, re.M)
            if len(r) != 1:
                return refuse('engine2: no number')
            count = int(r[0])
        count *= mult
        report('answer')
        print(f"s {'SATISFIABLE' if count else 'UNSATISFIABLE'}\nc s type mc\nc s exact arb int {count}")
        return 0
    finally:
        stop(child[0], 1)
        shutil.rmtree(w, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
