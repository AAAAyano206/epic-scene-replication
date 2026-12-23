#!/usr/bin/env python3
"""Verify every published video against its audit record and manifest.

The default mode is read-only. Use ``--update`` only after intentionally
changing a deliverable. It rebuilds ``evidence/videos.json`` after all other
checks pass.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path


EXPERIMENT = Path(__file__).resolve().parents[1]
OUTPUTS = EXPERIMENT / "outputs"
EVIDENCE = EXPERIMENT / "evidence"
TAKES = EXPERIMENT / "takes"
MANIFEST = EVIDENCE / "videos.json"


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def reject_lfs_pointer(path: Path) -> None:
    with path.open("rb") as stream:
        prefix = stream.read(80)
    if prefix.startswith(b"version https://git-lfs.github.com/spec/v1"):
        raise RuntimeError(
            f"{path} is a Git LFS pointer; run `git lfs pull` before verification"
        )


def probe(path: Path) -> dict[str, str | int]:
    reject_lfs_pointer(path)
    raw = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries",
            "stream=width,height,nb_frames,duration,r_frame_rate",
            "-of", "json", str(path),
        ],
        text=True,
    )
    streams = json.loads(raw).get("streams", [])
    if len(streams) != 1:
        raise ValueError(f"expected one video stream in {path}, got {len(streams)}")
    return streams[0]


def audit_index() -> dict[str, dict]:
    index: dict[str, dict] = {}

    def visit(value: object) -> None:
        if isinstance(value, dict):
            if "file" in value and "decoded" in value:
                name = str(value["file"])
                if name in index and index[name] != value:
                    raise ValueError(f"conflicting audit records for {name}")
                index[name] = value
            else:
                for child in value.values():
                    visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    for path in sorted(EVIDENCE.glob("*-audit.json")):
        visit(json.loads(path.read_text()))
    return index


def inspect(decode=False) -> list[dict]:
    if shutil.which("ffprobe") is None:
        raise RuntimeError("ffprobe is required to verify the videos")
    audits = audit_index()
    records: list[dict] = []
    paths = sorted([*OUTPUTS.glob("*.mp4"), *TAKES.glob("*.mp4")])
    if not paths:
        raise FileNotFoundError(
            "no videos found; run `git lfs pull` before delivery verification"
        )
    for path in paths:
        info = probe(path)
        digest = sha256(path)
        if path.parent == OUTPUTS:
            expected_seconds = 16.0 if "-slow" in path.name else 4.0
            if float(info["duration"]) != expected_seconds:
                raise ValueError(
                    f"{path.name}: expected {expected_seconds:g}s, "
                    f"got {info['duration']}s"
                )
            audit = audits.get(path.name)
            if audit is None:
                raise ValueError(f"missing decoded-frame audit for {path.name}")
            if audit["sha256"] != digest:
                raise ValueError(f"encoded SHA-256 mismatch for {path.name}")
            if decode:
                from review import check
                live = check(path)
                if live["decoded"] != audit["decoded"] or live["repeats"]:
                    raise ValueError(f"fresh decode does not match audit: {path.name}")
            if audit["repeats"]:
                raise ValueError(f"{path.name} contains repeated adjacent frames")
            if path.name.endswith("-slow.mp4") and path.name != "loads-slow.mp4":
                source = path.name.replace("-slow.mp4", ".mp4")
                if source not in audits:
                    raise ValueError(f"missing source audit for {path.name}")
                if audits[source]["decoded"] != audit["decoded"]:
                    raise ValueError(f"slow-motion decode differs from {source}")
        else:
            if int(info["nb_frames"]) != 107:
                raise ValueError(f"{path.name}: expected 107 decoder frames")
            receipt = EVIDENCE / f"{path.stem}-stream.txt"
            if not receipt.is_file() or digest not in receipt.read_text():
                raise ValueError(f"missing or incorrect stream receipt for {path.name}")
        records.append(
            {"name": str(path.relative_to(EXPERIMENT)), "sha256": digest, **info}
        )
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--update", action="store_true",
        help="replace evidence/videos.json after all checks pass",
    )
    parser.add_argument("--decode", action="store_true",
                        help="recompute frame hashes and repeated frames with OpenCV")
    args = parser.parse_args()
    records = inspect(args.decode)
    if args.update:
        previous = {r["name"] for r in json.loads(MANIFEST.read_text())} if MANIFEST.exists() else set()
        missing = previous - {r["name"] for r in records}
        if missing:
            raise ValueError(f"refusing to drop published files: {sorted(missing)}")
        MANIFEST.write_text(json.dumps(records, indent=1) + "\n")
        action = "updated"
    else:
        if not MANIFEST.is_file():
            raise FileNotFoundError(f"missing published manifest: {MANIFEST}")
        if records != json.loads(MANIFEST.read_text()):
            raise ValueError(
                "published video manifest differs; rerun with --update only if intentional"
            )
        action = "verified"
    print(f"{len(records)} films {action}")


if __name__ == "__main__":
    main()
