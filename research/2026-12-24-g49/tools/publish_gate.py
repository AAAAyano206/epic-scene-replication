#!/usr/bin/env python3
"""Read-only G49 publish gate: local media must be on origin/main as LFS pointers with matching objects."""
from __future__ import annotations

import re
import subprocess
import sys
import json
from pathlib import Path

G49 = Path(__file__).resolve().parents[1]
REPO = G49.parents[1]
REL = G49.relative_to(REPO).as_posix()
LFS_RE = re.compile(r"^oid sha256:([0-9a-f]{64})$", re.M)


def git(*args, binary=False):
    return subprocess.run(
        ["git", "-C", str(REPO), *args], capture_output=True, check=True,
        text=not binary,
    )


def origin_tree() -> set[str]:
    raw = git("ls-tree", "-r", "--name-only", "origin/main", "--", REL).stdout
    return set(raw.splitlines())


def lfs_ok(path: str) -> tuple[bool, str]:
    blob = git("show", f"origin/main:{path}", binary=True).stdout
    text = blob.decode("utf-8", "replace")
    if not text.startswith("version https://git-lfs.github.com/spec/v1"):
        return False, "not an LFS pointer"
    m = LFS_RE.search(text)
    if not m:
        return False, "pointer missing oid"
    oid = m.group(1)
    obj = REPO / ".git/lfs/objects" / oid[:2] / oid[2:4] / oid
    if not obj.is_file() or obj.stat().st_size == 0:
        return False, f"local LFS object missing {oid[:12]}"
    pm = re.search(r"^size (\d+)$", text, re.M)
    if pm and int(pm.group(1)) != obj.stat().st_size:
        return False, f"LFS size mismatch {path}"
    return True, "ok"


def main():
    remote = origin_tree()
    local = []
    for sub in ("takes", "media", "review"):
        local += sorted(p.relative_to(REPO).as_posix() for p in (G49 / sub).glob("*.mp4"))
    errors = []
    checked = 0
    if not local:
        print("ERROR: no local mp4 found")
        return 2
    takes = sorted(p.stem for p in (G49 / "takes").glob("*.mp4"))
    for rel in local:
        checked += 1
        if rel not in remote:
            errors.append(f"MISSING on origin/main: {rel}")
            continue
        ok, why = lfs_ok(rel)
        if not ok:
            errors.append(f"BAD LFS: {rel}: {why}")
    for n in takes:
        for suffix in ("-96.mp4", "-slow4x.mp4"):
            r = f"{REL}/media/{n}{suffix}"
            if r not in remote:
                errors.append(f"MISSING companion: {r}")
    print(json.dumps(
        {"takes": len(takes), "local_mp4": checked, "errors": errors, "ok": not errors},
        ensure_ascii=False,
    ))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
