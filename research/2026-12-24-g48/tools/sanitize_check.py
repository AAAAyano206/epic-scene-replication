#!/usr/bin/env python3
"""Pre-commit privacy scan for explicitly listed G48 paths only.

Blocks machine-local absolute paths, user names, internal coordination dirs,
private ports/loopback addresses and credential-like strings in text files.
Binary media are not text-scanned; their metadata is checked by the caller.
"""
import re, sys
from pathlib import Path

PATTERNS = [
    r"/Users/", r"/home/", r"/mnt/", r"/data/", r"sfs_turbo", r"ayano",
    r"AAAAyano", r"\.runtime/", r"127\.0\.0\.1", r"(?<![\d.])\b(?:53[0-9]{3}|54[0-9]{3})\b(?![\d.])",
    r"\bssh\b", r"password\s*[:=]", r"token\s*[:=]", r"secret\s*[:=]", r"AKIA[0-9A-Z]{16}",
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
]
TEXT_EXT = {".md", ".py", ".sh", ".json", ".jsonl", ".txt", ".yaml", ".yml", ".toml", ".cfg", ".csv"}

def main(paths):
    bad = []
    n = 0
    for raw in paths:
        p = Path(raw)
        files = [p] if p.is_file() else sorted(x for x in p.rglob("*") if x.is_file() and x.suffix.lower() in TEXT_EXT)
        for f in files:
            if f.name == "sanitize_check.py":
                continue
            if f.suffix.lower() not in TEXT_EXT:
                continue
            n += 1
            try:
                txt = f.read_text(errors="replace")
            except Exception as e:
                bad.append((str(f), 0, f"unreadable: {e}")); continue
            for i, line in enumerate(txt.splitlines(), 1):
                for pat in PATTERNS:
                    if re.search(pat, line):
                        bad.append((str(f), i, line.strip()[:140])); break
    for f, i, line in bad:
        print(f"{f}:{i}: {line}")
    print(f"sanitize_check: {n} text files scanned, {len(bad)} findings")
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
