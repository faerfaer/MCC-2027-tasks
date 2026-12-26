#!/usr/bin/env python3
"""Строгая проверка вывода по формату MCC (mccomp_format_25, Track 1 MC). Инфраструктура, 18.12.

  mcc_out_check.py <stdout-файл> [ожидаемое число]   → код 0 — формат верен (и число совпало), 1 — нет; причина в stdout

Правила: каждая строка — комментарий «c …» или строка «s …»; строка s ровно одна и только
SATISFIABLE / UNSATISFIABLE / UNKNOWN. При SAT/UNSAT обязательны «c s type mc», «c s log10-estimate X»
и «c s exact arb int N»; N = 0 ⇔ UNSATISFIABLE; X = log10(N) (−inf при 0) с точностью 1e-6.
Пустой вывод (тайм-аут, сигнал) — допустим, если ожидаемое число не задано.
"""
import math, re, sys


def main():
    lines = open(sys.argv[1], errors='replace').read().splitlines()
    want = sys.argv[2] if len(sys.argv) > 2 else None
    s = [l for l in lines if l.startswith('s ')]
    bad = [l for l in lines if l and not (l.startswith('c ') or l == 'c' or l.startswith('s '))]
    if bad: return f'посторонняя строка: {bad[0][:60]!r}'
    if not s:
        return None if want is None else 'нет строки s'
    if len(s) != 1: return f'строк s: {len(s)}'
    st = s[0][2:].strip()
    if st not in ('SATISFIABLE', 'UNSATISFIABLE', 'UNKNOWN'): return f'недопустимая строка s: {st!r}'
    if st == 'UNKNOWN':
        return None if want is None else 'UNKNOWN вместо числа'
    if 'c s type mc' not in lines: return 'нет «c s type mc»'
    ex = [l for l in lines if l.startswith('c s exact arb int ')]
    lg = [l for l in lines if l.startswith('c s log10-estimate ')]
    if len(ex) != 1 or len(lg) != 1: return 'нет (или не одна) строки exact / log10-estimate'
    n = ex[0].split()[-1]
    if not re.fullmatch(r'0|[1-9][0-9]*', n): return f'число не в десятичной записи: {n[:40]!r}'
    N = int(n)
    if (N == 0) != (st == 'UNSATISFIABLE'): return f'число {n[:20]} и строка s {st} не согласованы'
    x = lg[0].split()[-1]
    if N == 0:
        if x != '-inf': return f'log10 при нуле — {x}, нужно -inf'
    else:
        try: xv = float(x)
        except ValueError: return f'log10 не число: {x!r}'
        tv = math.log10(N) if N < 10**300 else len(n) - 1 + math.log10(int(n[:17]) / 10**16)
        if abs(xv - tv) > 1e-6 * max(1.0, abs(tv)): return f'log10 {x} ≠ {tv:.9f}'
    if want is not None and n != want: return f'число {n[:30]} ≠ эталону {want[:30]}'
    return None


if __name__ == '__main__':
    r = main()
    print('ok' if r is None else r)
    sys.exit(0 if r is None else 1)
