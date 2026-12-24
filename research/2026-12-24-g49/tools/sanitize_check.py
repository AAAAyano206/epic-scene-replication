#!/usr/bin/env python3
"""Scan public G49 files for credentials, internal paths, IPs, ports, session IDs."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

G49 = Path(__file__).resolve().parents[1]
REPO = G49.parents[1]

PATTERNS = {
    "ipv4": re.compile(r"\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b"),
    "internal_host": re.compile(r"\b(?:ecs-[\w-]+|forge" + r"4|sfs_" + r"turbo|g49-ayano-[\w-]+)\b"),
    "internal_path": re.compile(r"(?:/" + r"mnt/|/" + r"home/dev/|/" + r"root/|/" + r"Users/)"),
    "ssh_master": re.compile(r"ssh" + r"\s+-S\b"),
    "private_key": re.compile(r"BEGIN [A-Z ]*PRIVATE KEY|ssh-(?:rsa|ed25519)\s+AAAA"),
    "token": re.compile(r"(?:gh" + r"p_|github_" + r"pat_|AKIA[0-9A-Z]{16})"),
    "credential_word": re.compile(r"(?i)\b(?:password|passwd|secret|api[_-]?key)\s*[:=]\s*\S+"),
    "uuid_session": re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"),
    "five_digit_port": re.compile(r"\b[5-6][0-9]{4}\b"),
    "loopback": re.compile(r"\b(?:local" + r"host|127\." + r"0\.0\.1)\b"),
}


def tracked_or_new_files() -> list[Path]:
    r = subprocess.run(
        ["git", "-C", str(REPO), "status", "--porcelain", "--", str(G49.relative_to(REPO))],
        capture_output=True, text=True, check=True,
    )
    paths = []
    for line in r.stdout.splitlines():
        if not line.strip():
            continue
        p = line[3:].strip()
        if " -> " in p:
            p = p.split(" -> ", 1)[1]
        path = REPO / p
        if path.is_file():
            paths.append(path)
    return sorted(set(paths))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--json-out")
    a = ap.parse_args()
    paths = [Path(p).resolve() for p in a.paths] if a.paths else tracked_or_new_files()
    skip_ext = {".mp4", ".png", ".jpg", ".jpeg", ".npz", ".pt", ".glb"}
    findings = []
    scanned = 0
    for p in paths:
        if not p.is_file() or p.suffix.lower() in skip_ext:
            continue
        try:
            txt = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        scanned += 1
        rel = p.relative_to(REPO).as_posix() if str(p).startswith(str(REPO)) else str(p)
        for name, pat in PATTERNS.items():
            for m in pat.finditer(txt):
                line = txt.count("\n", 0, m.start()) + 1
                snippet = txt[max(0, m.start() - 25): m.end() + 25].replace("\n", " ")
                # Allow explicit sanitized placeholders.
                if any(tok in snippet for tok in ("<SESSION-ID>", "<LOCAL-PATH>", "<REDACTED>")):
                    continue
                findings.append({"file": rel, "line": line, "pattern": name, "snippet": snippet})
    out = {"schema": "g49-sanitize-check/1", "scanned_text_files": scanned, "findings": findings, "ok": not findings}
    txt = json.dumps(out, indent=2, ensure_ascii=False)
    if a.json_out:
        Path(a.json_out).write_text(txt + "\n")
    print(txt if findings else json.dumps({**out, "findings": []}, ensure_ascii=False))
    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
