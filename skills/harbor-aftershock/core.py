from pathlib import Path
import json, hashlib, sys

ROOT = Path(__file__).resolve().parents[2]
for d in ["harbor-impact", "harbor-city"]:
    sys.path.append(str(ROOT / "skills" / d))
BASE = ROOT / "research/2026-12-14-harbor-aftershock"
LOG = BASE / "logs"
OUT = BASE / "outputs"
CACHE = ROOT / ".runtime/aftershock"
PREV = BASE.parent / "2026-12-14-harbor-impact"
SOURCE = PREV / "outputs/breakaway-final.blend"
for folder in [LOG, OUT, CACHE, BASE / "shots"]:
    folder.mkdir(parents=True, exist_ok=True)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read(p):
    return json.loads(Path(p).read_text())


def write(p, x):
    Path(p).write_text(json.dumps(x, ensure_ascii=False, indent=2, default=str) + "\n")
