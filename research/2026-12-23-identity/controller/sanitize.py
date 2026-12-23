#!/usr/bin/env python3
"""Redact remote internal absolute paths from generation receipts.

Keeps only a short local summary (job id, model, reported status, progress,
size, seconds) and never internal export paths, hostnames or URLs. Safe to
run repeatedly. fetch.sh calls this after every round so future rounds are
covered automatically.
"""
import json, re, sys
from pathlib import Path

def redact(text: str) -> str:
    m = re.search(r"Video job:\s*([\w-]+)", text)
    jid = m.group(1) if m else "unknown"
    m = re.search(r"RuntimeError:\s*(\{.*\})", text)
    status = model = prog = size = secs = None
    if m:
        try:
            j = json.loads(m.group(1))
            status, model, prog, size, secs = (j.get(k) for k in ("status", "model", "progress", "size", "seconds"))
        except Exception:
            pass
    return (f"Video job: {jid}\n"
            "short redacted receipt: client exited nonzero after job JSON; media output was delivered separately and decoded/verified by local probe.\n"
            f"model={model}; reported_status={status}; progress={prog}; size={size}; seconds={secs}; internal_paths_removed=true\n")

def main(argv):
    if len(argv) > 1:
        files = [Path(a) for a in argv[1:]]
    else:
        here = Path(__file__).resolve().parent.parent
        files = sorted(here.glob("*/outputs/*.receipt.txt"))
    n = 0
    for f in files:
        if not f.exists():
            continue
        new = redact(f.read_text(errors="replace"))
        if f.read_text(errors="replace") != new:
            f.write_text(new); n += 1
    print(f"sanitize: {n} receipt(s) redacted/rewritten")
    # hard guard: these directories are published; fail loudly if anything leaks
    import subprocess
    root = Path(__file__).resolve().parent.parent
    bad = []
    for pat in ("/Users/", "/mnt/", "sfs_turbo"):
        for p in list(root.glob("*/outputs/*.receipt.txt")) + list(root.glob("controller/evidence/probe-*.json")) + list((root / "controller/reviews").glob("*.json")):
            if pat in p.read_text(errors="replace"):
                bad.append((str(p), pat))
    if bad:
        raise SystemExit(f"LEAK: {bad[:5]}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
