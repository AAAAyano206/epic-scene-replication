#!/usr/bin/env python3
"""Persistent batch-completion check for G48 node B takes (replaces .sampled polling).

Evidence policy (real observed on node B):
  * logs/<name>.done   — marker written when generation recovered/closed (often 0 bytes; existence only)
  * logs/<name>.code   — client exit code (often 1 even for a complete take; recorded, NOT used as pass)
  * logs/<name>.sha    — "<sha256>  takes/<name>.mp4" (sha256sum output) written on node
  * takes/<name>.mp4   — the actual media, must be non-empty and hash to .sha
A take is DONE only if all of .done/.code/.sha + the real take exist and remote sha256(take) == .sha.
NEVER waits on or trusts `.sampled` (that was an S3 upload marker that can lag/never appear).

Usage:
  python3 tools/batch_status.py --round p3-tr-shuf-bc
  python3 tools/batch_status.py --names p4-tr-zero-s1,p4-tr-zero-s2,p4-tr-zero-s3
  python3 tools/batch_status.py --round p4-tr-zero --json
Env: G48_REMOTE_ROOT (default /mnt/sfs_turbo/export/g48-ayano-b-1224-0032),
     G48_REMOTE_HOST (default b), G48_SSH_SOCKET (default repo/.runtime/forge4/b).
Exit 0 iff every requested take is DONE (with hash match + local hash match if local take exists).
"""
import argparse
import hashlib
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]          # research/2026-12-24-g48
REPO = ROOT.parents[1]
SOCK = os.environ.get("G48_SSH_SOCKET", str(REPO / ".runtime" / "forge4" / "b"))
HOST = os.environ.get("G48_REMOTE_HOST", "b")
REMOTE = os.environ.get("G48_REMOTE_ROOT", "/mnt/sfs_turbo/export/g48-ayano-b-1224-0032")


def remote_lines(names):
    # One SSH call; no writes on remote; quote every name/root as data.
    script = (
        f"B={shlex.quote(REMOTE)}; "
        "for n in " + " ".join(shlex.quote(n) for n in names) + "; do "
        "d=$(test -f \"$B/logs/$n.done\" && echo 1 || echo 0); "
        "c=$(test -f \"$B/logs/$n.code\" && tr -d '\\r\\n' < \"$B/logs/$n.code\" || echo missing); "
        "s=$(test -f \"$B/logs/$n.sha\" && cut -d' ' -f1 \"$B/logs/$n.sha\" || echo missing); "
        "f=\"$B/takes/$n.mp4\"; "
        "if [ -f \"$f\" ]; then sz=$(stat -c%s \"$f\"); rh=$(sha256sum \"$f\" | cut -d' ' -f1); else sz=0; rh=missing; fi; "
        "printf '%s|%s|%s|%s|%s|%s\\n' \"$n\" \"$d\" \"$c\" \"$s\" \"$sz\" \"$rh\"; done"
    )
    r = subprocess.run(["ssh", "-S", SOCK, "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", HOST, script],
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError(f"ssh status failed rc={r.returncode}: {r.stderr.strip()[:300]}")
    return [ln for ln in r.stdout.splitlines() if ln.count("|") == 5]


def local_sha(p: Path):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--round", help="round name -> reads controller/rounds/<round>.json names")
    g.add_argument("--names", help="comma-separated take names")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.round:
        spec = json.loads((ROOT / "controller" / "rounds" / f"{a.round}.json").read_text())
        names = list(spec["names"])
    else:
        names = [x for x in a.names.split(",") if x]
    try:
        rows = remote_lines(names)
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: {e}"); return 2
    out, all_ok = [], True
    for ln in rows:
        n, d, code, sha, sz, rh = ln.split("|")
        ok = (d == "1" and code != "missing" and sha not in ("missing", "") and rh == sha and sz != "0")
        lp = ROOT / "takes" / f"{n}.mp4"
        lsha = local_sha(lp) if lp.is_file() else None
        if lsha is not None and lsha != rh:
            ok = False
        rec = {"name": n, "done_marker": d == "1", "code_file": code, "sha_file_ok": bool(sha not in ("missing", "") and rh == sha),
               "remote_take_bytes": int(sz) if sz.isdigit() else 0, "remote_sha256": rh,
               "local_take": bool(lp.is_file()), "local_sha_matches": (lsha == rh) if lsha is not None else None,
               "status": "DONE" if ok else ("RUNNING_OR_PARTIAL" if d == "0" else "BAD_MISMATCH")}
        all_ok &= ok
        out.append(rec)
    for rec in out:
        if a.json:
            print(json.dumps(rec, ensure_ascii=False))
        else:
            print(f"{rec['name']}: {rec['status']} done={rec['done_marker']} code={rec['code_file']} bytes={rec['remote_take_bytes']} sha_ok={rec['sha_file_ok']} local={rec['local_take']} local_sha_ok={rec['local_sha_matches']}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
