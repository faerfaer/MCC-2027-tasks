"""RegressAll: накопительный список «ранее решённое» R (свод 18.12, П6/П7; разбор INFRA_REVIEW_SVOD2 п. 2).
python3 regress_all.py OUT_PREFIX DIR [DIR …]
DIR — итоги ВЛИТЫХ конфигураций: папка Stand (lisa.csv/integ.csv) или WideStand (stand/wide/results/*.csv).
Пишет OUT_PREFIX.csv (id,best_time,count,source) и OUT_PREFIX_1042.txt / OUT_PREFIX_wide.txt — списки для ids_file.
Число берётся первое встреченное; если числа разошлись — стоп (это неверный ответ, R не строится)."""
import csv, os, sys
csv.field_size_limit(10**9)
out, dirs = sys.argv[1], sys.argv[2:]
R = {}
for d in dirs:
    for sub in ('', 'stand/wide/results'):
        for s in ('lisa', 'integ'):
            p = os.path.join(d, sub, f'{s}.csv')
            if not os.path.exists(p): continue
            for r in csv.DictReader(open(p)):
                if r['result'] != 'SOLVED': continue
                k, c, t = r['id'], r['count'].strip(), float(r['time_s'])
                if k in R and R[k][1] != c: sys.exit(f'РАСХОЖДЕНИЕ {k}: {R[k][1]} / {c} ({d}) — R не строю')
                if k not in R or t < R[k][0]: R[k] = (t, c, os.path.basename(d.rstrip('/')))
w = csv.writer(open(out + '.csv', 'w', newline='')); w.writerow(['id', 'best_time', 'count', 'source'])
for k in sorted(R): w.writerow([k, f'{R[k][0]:.2f}', R[k][1], R[k][2]])
open(out + '_1042.txt', 'w').write(','.join(k for k in sorted(R) if '/wide/' not in k) + '\n')
open(out + '_wide.txt', 'w').write(','.join(k for k in sorted(R) if '/wide/' in k) + '\n')
print(f"R: {len(R)} задач (1042: {sum('/wide/' not in k for k in R)}, широкий: {sum('/wide/' in k for k in R)})")
