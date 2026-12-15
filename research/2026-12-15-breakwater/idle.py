"""Wait for an idle workstation. An acknowledged job is never resubmitted."""

import sys, subprocess as sp, time
from take import here, kw

root = here.parents[1]
scratch = root / ".runtime/breakwater"
scratch.mkdir(parents=True, exist_ok=True)
pool = []
for arg in sys.argv[1:]:
    n, seed, *asset = arg.split(":")
    src = asset or [str(here / "outputs/frames" / (n + ".png"))]
    p = here / "logs" / (n + ".jsonl")
    logfile = scratch / (n + ".log")
    for t in range(55):
        if p.exists():
            if p.stat().st_size or not logfile.exists() or "No POST sent" not in logfile.read_text():
                raise RuntimeError("Check existing submission " + n)
            p.unlink()
            with (scratch / "idle.txt").open("a") as record:
                print(n, "No POST sent", file=record)
        try:
            if not kw["remote_preflight"]()["ready"]:
                time.sleep(14)
                continue
        except Exception:
            time.sleep(10)
            continue
        with logfile.open("w") as f:
            job = sp.Popen(
                [sys.executable, here / "take.py", "submit", n, seed, *src], stdout=f, stderr=sp.STDOUT
            )
        for k in range(130):
            if job.poll() != None or "submitted " in logfile.read_text():
                break
            time.sleep(1)
        if "No POST sent" in logfile.read_text() and p.exists() and not p.stat().st_size:
            time.sleep(8)
            continue
        print(n, logfile.read_text()[:120], flush=True)
        pool.append(job)
        break
    else:
        print(n, "no free workstation")
print("exit", [p.wait() for p in pool])
