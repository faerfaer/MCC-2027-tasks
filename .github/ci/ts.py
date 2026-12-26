# Прокладка для разбора WideGap: запускает команду, stdout — как есть, к кускам stderr приписывает время от старта «[12.3] ».
import os, subprocess, sys, time, select
t0 = time.monotonic()
p = subprocess.Popen(sys.argv[1:], stderr=subprocess.PIPE)
fd = p.stderr.fileno()
while True:
    r, _, _ = select.select([fd], [], [], 0.5)
    if r:
        b = os.read(fd, 65536)
        if not b: break
        sys.stderr.write(f"[{time.monotonic()-t0:.1f}] " + b.decode('utf-8', 'replace')); sys.stderr.flush()
    elif p.poll() is not None and not select.select([fd], [], [], 0)[0]: break
p.wait(); sys.stderr.write(f"[{time.monotonic()-t0:.1f}] END rc={p.returncode}\n"); sys.exit(p.returncode)
