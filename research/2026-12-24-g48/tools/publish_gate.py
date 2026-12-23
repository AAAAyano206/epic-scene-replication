#!/usr/bin/env python3
"""Publish gate for G48: every local take/cut/slow-mo/compare mp4 must exist on origin/main.

Run after `git fetch origin main`. Read-only. Exit 1 on any missing/mismatched media.
Checks:
  1. takes/<name>.mp4, media/<name>-96.mp4, media/<name>-slow4x.mp4 present in origin/main tree for each take.
  2. each remote media path is a Git LFS pointer whose object exists in the local LFS store.
  3. each round's review/compare-<round>.mp4 (if tools/compare_rounds.sh was run) is pushed too.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]                   # research/2026-12-24-g48
REPO = ROOT.parents[1]
REL = ROOT.relative_to(REPO).as_posix()
LFS_RE = re.compile(r"^oid sha256:([0-9a-f]{64})$", re.M)


def git(*args, binary=False):
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, check=True,
                          text=not binary)


def tree():
    raw = git("ls-tree", "-r", "--name-only", "origin/main", "--", REL).stdout
    return set(raw.splitlines())


def lfs_ok(path):
    blob = git("show", f"origin/main:{path}", binary=True).stdout
    if not blob.startswith(b"version https://git-lfs.github.com/spec/v1"):
        return False, "not an LFS pointer (plain blob)"
    m = LFS_RE.search(blob.decode("utf-8", "replace"))
    if not m:
        return False, "pointer has no oid"
    oid = m.group(1)
    obj = REPO / ".git" / "lfs" / "objects" / oid[:2] / oid[2:4] / oid
    if not obj.is_file() or obj.stat().st_size == 0:
        return False, f"LFS object missing locally for {oid[:12]}"
    pm = re.search(r"^size (\d+)$", blob.decode("utf-8", "replace"), re.M)
    if pm and int(pm.group(1)) != obj.stat().st_size:
        return False, f"LFS size mismatch for {path}"
    return True, "ok"


def main():
    remote = tree()
    local = sorted(p.relative_to(REPO).as_posix() for p in (ROOT / "takes").glob("*.mp4"))
    local += sorted(p.relative_to(REPO).as_posix() for p in (ROOT / "media").glob("*.mp4"))
    local += sorted(p.relative_to(REPO).as_posix() for p in (ROOT / "review").glob("compare-*.mp4"))
    errors, checked = [], 0
    if not local:
        print("ERROR: no local mp4 found — wrong tree?"); return 2
    for rel in local:
        checked += 1
        if rel not in remote:
            errors.append(f"MISSING on origin/main: {rel}")
        elif rel.startswith(f"{REL}/takes/") or rel.startswith(f"{REL}/media/") or rel.startswith(f"{REL}/review/"):
            ok, why = lfs_ok(rel)
            if not ok:
                errors.append(f"BAD LFS: {rel}: {why}")
    # every take must have a viewable 96 cut + 4x slow-mo (except raw bare? bare also has them)
    names = sorted(p.stem for p in (ROOT / "takes").glob("*.mp4"))
    for n in names:
        # takes/b1-s* is published in media/ under the viewable name bare-s*
        media_name = "bare-" + n[3:] if n.startswith("b1-") else n
        for suffix in ("-96.mp4", "-slow4x.mp4"):
            r = f"{REL}/media/{media_name}{suffix}"
            if r not in remote:
                errors.append(f"MISSING companion cut: {r}")
    # side-by-side comparisons, if built
    cmps = sorted(f"{REL}/review/{p.name}" for p in (ROOT / "review").glob("compare-*.mp4"))
    present = [c for c in cmps if c in remote]
    print(f"takes={len(names)} local_mp4={checked} compare_local={len(cmps)} compare_on_main={len(present)} errors={len(errors)}")
    for e in errors[:60]:
        print(" -", e)
    if len(errors) > 60:
        print(f" ... {len(errors)-60} more errors")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
