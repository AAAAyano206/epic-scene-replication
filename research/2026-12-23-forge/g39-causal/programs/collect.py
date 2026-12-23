"""Verify one recovered job, copy the original movie and retain a scrubbed record."""
from pathlib import Path
import hashlib
import json
import shutil
import sys


source = Path(sys.argv[1])
target = Path(sys.argv[2])
name = sys.argv[3]
assert name in (
    "base-1", "local-1", "base-2", "local-2",
    "strict-base", "strict-local", "pinned-base", "pinned-local",
)
record = json.loads((source / name / "response.json").read_text())
movie = source / name / "result.mp4"
assert record["name"] == name and record["status"] == "completed"
assert hashlib.sha256(movie.read_bytes()).hexdigest() == record["output_sha256"]
target.mkdir(parents=True, exist_ok=True)
shutil.copyfile(movie, target / f"{name}.mp4")
record.pop("id", None)
record["submitted"] = round(record["submitted"], 3)
record["finished"] = round(record["finished"], 3)
(target / f"{name}.json").write_text(json.dumps(record, indent=2) + "\n")
print(name, movie.stat().st_size, record["elapsed_s"])
