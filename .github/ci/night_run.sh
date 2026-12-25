#!/bin/bash
# Один решатель на одной задаче ночного теста (NightArchive). Аргументы: метка, команда (@FILE@, TL), часы, ГиБ памяти. TID — условный id night/arch/NNN.
set -u
NAME=$1; CMD=$2; HOURS=$3; MEMG=$4
sudo swapoff -a || true
sudo mkdir -p /sys/fs/cgroup/stand/base
echo "+memory +pids" | sudo tee /sys/fs/cgroup/stand/cgroup.subtree_control >/dev/null
sudo chown -R "$(id -u):$(id -g)" /sys/fs/cgroup/stand
sudo sh -c "echo $$ > /sys/fs/cgroup/stand/base/cgroup.procs"
chmod +x bin/* 2>/dev/null || true
TL=$(python3 -c "print(int(float('$HOURS')*3600))"); MB=$(python3 -c "print(int(float('$MEMG')*1024))")
N=$(basename "$TID")
printf 'id,family\n%s,arch\n' "$TID" > one.csv
export CGRUN_CMD="${CMD//TL/$TL}"
echo "команда: $CGRUN_CMD"
python3 mcc/stand/run.py \
  --cmd "python3 $PWD/tasks/.github/ci/cgrun.py --mem-mb $MB --peaks $PWD/peak.tsv --tag {file} --env-cmd" \
  --tasks one.csv --root sel --timeout $TL --mem-gib 64 --jobs 1 --all-copies \
  --out "res.csv" 2> log.txt || true
tail -3 log.txt
python3 - "$NAME" "$N" <<'PY'
import csv, sys, os
csv.field_size_limit(10**9)
name, n = sys.argv[1], sys.argv[2]
rows = list(csv.DictReader(open('res.csv', newline=''))) if os.path.exists('res.csv') else [{'id': os.environ['TID'], 'result': 'NO_RUN'}]
pk = {}
if os.path.exists('peak.tsv'):
    for l in open('peak.tsv'):
        p = l.rstrip('\n').split('\t')
        if len(p) >= 3: pk = {'peak_mb': p[1], 'oom_kill': p[2]}
for r in rows: r.pop('stderr_tail', None); r.update(pk)
keys = list(dict.fromkeys(k for r in rows for k in r))
w = csv.DictWriter(open(f'night__{name}__{n}.csv', 'w', newline=''), fieldnames=keys); w.writeheader(); w.writerows(rows)
for r in rows: print(r.get('result'), r.get('count', '')[:60], r.get('time_s'))
PY
