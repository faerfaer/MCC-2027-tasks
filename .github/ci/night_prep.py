#!/usr/bin/env python3
"""Подготовка ночного теста на архиве присланных задач MCC (приказ Главкома 20.12 14:45, слово владельца 14:43–14:45).

1. Нормализованный sha256 наших задач (все *.cnf* в каталоге задач MCC-2027-tasks: 1042 + 200 задач 2026 и прочие).
2. Записи Zenodo (только разрешённые; 2024 — запрещены и отвергаются): скачивание файлов, кроме явных WMC/PMC,
   обход архивов (tar/zip, вложенные .xz/.bz2/.gz/.lzma), отбор формул с заголовком «c t mc» (или без строки «c t»).
3. Выбросить совпавшие с нашими (по нормализованному sha256) и дубликаты внутри архива; из остатка — N случайных (зерно).
Наружу (stdout и list.csv): только «условный номер | sha256 | размер». Имена файлов — только в mapping.csv (артефакт).

Нормализация: распаковка; строки, начинающиеся с «c», выбрасываются; заголовок «p cnf N M» — как «p cnf N M»;
литералы разбиваются по пробелам, клаузы — по 0; каждая клауза пишется строкой «l1 l2 … 0». sha256 от этого текста.
"""
import argparse, bz2, csv, gzip, hashlib, io, json, lzma, os, random, re, sys, tarfile, urllib.request, zipfile

FORBIDDEN = {'14969231', '14249068'}   # MCC 2024 — не скачивать никогда


def decompress(name, data):
    for ext, f in (('.xz', lzma.decompress), ('.lzma', lzma.decompress), ('.bz2', bz2.decompress), ('.gz', gzip.decompress)):
        if name.endswith(ext):
            return name[:-len(ext)], f(data)
    return name, data


def norm_hash(text_bytes):
    """Возвращает (sha256 нормализованного текста, тип 'mc'/'wmc'/'pmc'/'' по строке «c t», число переменных, клауз)."""
    h = hashlib.sha256(); typ = ''; nv = nc = None; cur = []; ok = False
    for raw in text_bytes.split(b'\n'):
        line = raw.strip()
        if not line:
            continue
        if line[:1] == b'c':
            m = re.match(rb'c\s+t\s+(\w+)', line)
            if m and not typ:
                typ = m.group(1).decode(errors='replace').lower()
            continue
        if line[:1] == b'p':
            parts = line.split()
            if len(parts) >= 4 and parts[1] == b'cnf':
                nv, nc = int(parts[2]), int(parts[3]); ok = True
                h.update(b'p cnf %d %d\n' % (nv, nc))
            continue
        for tok in line.split():
            if tok == b'0':
                h.update(b' '.join(cur) + b' 0\n'); cur = []
            else:
                cur.append(tok)
    if cur:
        h.update(b' '.join(cur) + b' 0\n')
    return (h.hexdigest() if ok else None), typ, nv, nc


def walk(name, data, out, depth=0):
    """Обойти архив/файл; out(name, bytes) — для каждой формулы."""
    if depth > 3:
        return
    low = name.lower()
    if low.endswith(('.tar', '.tar.gz', '.tgz', '.tar.xz', '.tar.bz2')):
        try:
            with tarfile.open(fileobj=io.BytesIO(data)) as t:
                for m in t:
                    if m.isfile():
                        walk(m.name, t.extractfile(m).read(), out, depth + 1)
        except tarfile.TarError as e:
            print(f'::warning::tar {name}: {e}', file=sys.stderr)
        return
    if low.endswith('.zip'):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for i in z.infolist():
                if not i.is_dir():
                    walk(i.filename, z.read(i), out, depth + 1)
        return
    base, plain = decompress(name, data)
    if base.lower().endswith(('.cnf', '.dimacs')) or (plain[:200].lstrip().startswith((b'c', b'p')) and b'p cnf' in plain[:100000]):
        out(name, plain)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ours', required=True, help='каталог наших задач (MCC-2027-tasks)')
    ap.add_argument('--records', required=True, help='записи Zenodo через запятую')
    ap.add_argument('--n', type=int, default=200); ap.add_argument('--seed', type=int, default=20261220)
    ap.add_argument('--work', default='work'); ap.add_argument('--sel', default='sel')
    a = ap.parse_args()
    recs = [r.strip() for r in a.records.split(',') if r.strip()]
    bad = [r for r in recs if r in FORBIDDEN]
    if bad:
        sys.exit(f'ЗАПРЕЩЕНО: записи MCC 2024 {bad} не скачиваются')
    os.makedirs(a.work, exist_ok=True); os.makedirs(a.sel, exist_ok=True)
    ours = set(); nours = 0
    for root, _, files in os.walk(a.ours):
        if '/.git' in root:
            continue
        for f in files:
            if '.cnf' in f:
                p = os.path.join(root, f)
                h, *_ = norm_hash(decompress(f, open(p, 'rb').read())[1])
                if h:
                    ours.add(h); nours += 1
    print(f'наших формул {nours}, различных хешей {len(ours)}')
    cand = {}; stat = {'всего': 0, 'wmc/pmc': 0, 'наши': 0, 'дубликаты': 0, 'без заголовка': 0}
    for rec in recs:
        meta = json.load(urllib.request.urlopen(f'https://zenodo.org/api/records/{rec}', timeout=120))
        for f in meta.get('files', []):
            key = f['key']; low = key.lower()
            if any(s in low for s in ('wmc', 'pmc', 'track2', 'track3')):
                print(f'{rec}: пропуск {key} (не MC)'); continue
            url = f['links']['self']; path = os.path.join(a.work, f'{rec}_{os.path.basename(key)}')
            print(f'{rec}: скачиваю {key} ({f.get("size", 0) / 1e6:.1f} МБ)'); sys.stdout.flush()
            urllib.request.urlretrieve(url, path)
            data = open(path, 'rb').read()

            def out(name, plain, rec=rec):
                stat['всего'] += 1
                h, typ, nv, nc = norm_hash(plain)
                if not h:
                    stat['без заголовка'] += 1; return
                if typ in ('wmc', 'pmc', 'pwmc'):
                    stat['wmc/pmc'] += 1; return
                if h in ours:
                    stat['наши'] += 1; return
                if h in cand:
                    stat['дубликаты'] += 1; return
                cand[h] = (rec, name, len(plain), nv, nc)
            walk(key, data, out)
            os.remove(path)
    print('итог обхода:', stat, 'кандидатов', len(cand))
    keys = sorted(cand); random.Random(a.seed).shuffle(keys); pick = keys[:a.n]
    lw = csv.writer(open('list.csv', 'w', newline='')); lw.writerow(['номер', 'sha256_норм', 'байт', 'перем', 'клауз'])
    mw = csv.writer(open('mapping.csv', 'w', newline='')); mw.writerow(['номер', 'sha256_норм', 'запись', 'имя в архиве'])
    need = {h: i for i, h in enumerate(pick)}
    for i, h in enumerate(pick):
        rec, name, size, nv, nc = cand[h]
        lw.writerow([f'{i:03d}', h, size, nv, nc]); mw.writerow([f'{i:03d}', h, rec, name])
    # второй проход: записать выбранные формулы (как есть, сжатые xz) — только в каталог выборки (артефакт)
    for rec in recs:
        meta = json.load(urllib.request.urlopen(f'https://zenodo.org/api/records/{rec}', timeout=120))
        for f in meta.get('files', []):
            key = f['key']; low = key.lower()
            if any(s in low for s in ('wmc', 'pmc', 'track2', 'track3')):
                continue
            path = os.path.join(a.work, f'{rec}_{os.path.basename(key)}')
            urllib.request.urlretrieve(f['links']['self'], path)

            def out2(name, plain):
                h, typ, *_ = norm_hash(plain)
                if h in need:
                    open(os.path.join(a.sel, f'{need.pop(h):03d}.cnf.xz'), 'wb').write(lzma.compress(plain))
            walk(key, open(path, 'rb').read(), out2)
            os.remove(path)
    print(f'выбрано {len(pick)} (зерно {a.seed}); записано файлов {len(pick) - len(need)}; не найдено при втором проходе {len(need)}')
    if need:
        sys.exit(1)


if __name__ == '__main__':
    main()
