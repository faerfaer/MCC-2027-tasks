#!/usr/bin/env python3
"""Инструкции новее Sandy Bridge в статическом бинарнике (Инфраструктура, 18.12).

  isa_scan.py <бинарник>   → код 0 — вне разрешённого нет; 1 — есть (список функций)

Машины MCC 2021–2023 (StarExec): Xeon E5-2609 (Sandy Bridge, 2012) — AVX есть, AVX2/FMA/BMI/MOVBE/F16C/AVX-512 нет.
Разрешено:
  * варианты функций glibc, которые она сама выбирает по процессору (…_avx2, …_evex, …_avx512…, …_fma, …_movbe, …_rtm);
  * hqtriplecost_hw — наш объект с выбором ветки во время работы (kernel/build_competition.sh);
  * tzcnt: та же кодировка, что rep bsf (F3 0F BC); GCC без -mbmi ставит её как bsf для __builtin_ctz.
    На ненулевом входе одинаковы; на нуле — разные (старый процессор оставляет регистр как был).
    Поэтому tzcnt не запрещён, но считается отдельно, а поведение проверяет прогон под Intel SDE -snb.
"""
import collections, re, subprocess, sys

BAD = re.compile(r'\b(pdep|pext|bzhi|shlx|shrx|sarx|rorx|mulx|andn|bextr|blsi|blsr|blsmsk|lzcnt|movbe|adcx|adox|'
                 r'vfmadd\w*|vfmsub\w*|vfnmadd\w*|vfnmsub\w*|vcvtph2ps|vcvtps2ph|vpbroadcast\w*|vperm2i128|vinserti128|'
                 r'vextracti128|vpgather\w*|vgather\w*|vpmaskmov\w*|vpsllv\w*|vpsrlv\w*|vpsrav\w*|vpermd|vpermq)\b')
YMMINT = re.compile(r'\b(vp\w+)\b.*%ymm')
ZMM = re.compile(r'%zmm|%k[1-7]\b|\{%k')
GLIBC = re.compile(r'_(avx2|evex\w*|avx512\w*|avx|rtm|movbe|fma4?|sse4\w*|ssse3|erms|unaligned\w*|x86_64_v\d|vzeroupper)\b|_avx2_|_evex_|avx512')
OK_FN = ('hqtriplecost_hw',)


def main():
    asm = subprocess.run(['objdump', '-d', '--no-show-raw-insn', sys.argv[1]], capture_output=True, text=True, check=True).stdout
    fn = None; hits = collections.defaultdict(collections.Counter); tz = collections.Counter()
    for l in asm.splitlines():
        m = re.match(r'^[0-9a-f]+ <(.+)>:', l)
        if m: fn = m.group(1); continue
        if '\t' not in l: continue
        ins = l.split('\t', 1)[1].strip(); op = ins.split()[0] if ins else ''
        if op == 'tzcnt': tz[fn] += 1; continue
        mm = BAD.search(ins)
        k = mm.group(1) if mm else ('AVX2:' + op if YMMINT.search(ins) else ('AVX512:' + op if ZMM.search(ins) else None))
        if k and not GLIBC.search(fn or '') and not any(o in (fn or '') for o in OK_FN): hits[fn][k] += 1
    print(f'tzcnt (= rep bsf): {sum(tz.values())} в {len(tz)} функциях — поведение на нуле проверяет SDE -snb')
    if hits:
        print(f'ЗАПРЕЩЁННЫЕ инструкции вне разрешённого: {len(hits)} функций')
        for f, c in sorted(hits.items(), key=lambda x: -sum(x[1].values()))[:30]: print(f'  {f[:100]}  {dict(c.most_common(4))}')
        return 1
    print('вне разрешённого инструкций новее Sandy Bridge нет')
    return 0


if __name__ == '__main__':
    sys.exit(main())
