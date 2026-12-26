"""Ворота: «превышение бюджета» (решение владельца 18.12 08:20). Только предупреждение — механизм чинит его хозяин.
Вход: папки с журналами stderr (*.err.xz), записанными через ts.py («[t] » — секунды от старта).
Считает: SUP — от «sup first attempt» до строки статистики «sup n» против --sup-sec (по умолчанию 10 с);
маршруты корня — по строкам «c <маршрут> refused (...) … budget B … time X»: X > B.
Порог: больше бюджета в 1,2 раза и на 1 с. Итог — в $GITHUB_STEP_SUMMARY и в журнал (::warning)."""
import lzma, os, re, sys

TS = re.compile(r"\[(\d+(?:\.\d+)?)\] ")
SUP_SEC = float(os.environ.get('SUP_SEC', '10'))

def t_at(text, i):
    t = None
    for m in TS.finditer(text, 0, i + 1): t = float(m.group(1))
    return t

over = []
for d in sys.argv[1:]:
    if not os.path.isdir(d): continue
    for f in sorted(os.listdir(d)):
        if not f.endswith('.err.xz'): continue
        task = f[:-7].replace('__', '/')
        text = lzma.open(os.path.join(d, f), 'rt', errors='replace').read()
        a, b = text.find('sup first attempt'), text.find('sup n ')
        if a >= 0 and b > a:
            ta, tb = t_at(text, a), t_at(text, b)
            if ta is not None and tb is not None and tb - ta > SUP_SEC * 1.2 + 1:
                over.append((task, 'SUP', SUP_SEC, round(tb - ta, 1)))
        flat = TS.sub('', text)
        for m in re.finditer(r"c (\w+) refused \([^)]*\)[^\n]*?budget ([0-9.]+)[^\n]*?time ([0-9.]+)", flat):
            route, B, X = m.group(1), float(m.group(2)), float(m.group(3))
            if X > B * 1.2 + 1: over.append((task, route, B, round(X, 1)))

lines = [f"### Превышение бюджета: {len(over)}"]
by = {}
for t, r, B, X in over: by.setdefault(r, []).append((X / B if B else 0, t, B, X))
for r, v in sorted(by.items()):
    v.sort(reverse=True)
    lines.append(f"- **{r}**: {len(v)} задач; хуже всех: " + "; ".join(f"{t} {X} с при {B:g}" for _, t, B, X in v[:5]))
out = "\n".join(lines) + "\n"
print(out)
if over: print(f"::warning title=Превышение бюджета::{len(over)} случаев (" + ", ".join(f"{r} {len(v)}" for r, v in by.items()) + ") — не ошибка ворот, хозяину механизма")
s = os.environ.get('GITHUB_STEP_SUMMARY')
if s: open(s, 'a').write(out)
