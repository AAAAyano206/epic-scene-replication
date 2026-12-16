"""Select a continuous 96 Hz window containing both contact intervals."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "physics" / "shot-087-96hz.json"
OUTPUT = HERE / "trajectory.json"
MARGIN = 16


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main() -> None:
    source = json.loads(SOURCE.read_text())
    frames = source["frames"]
    active = [index for index, frame in enumerate(frames) if frame["contact"]["active"]]
    if not active:
        raise RuntimeError("96 Hz trajectory has no active contact sample")
    runs = []
    for index in active:
        if not runs or index != runs[-1][-1] + 1:
            runs.append([index])
        else:
            runs[-1].append(index)
    if len(runs) != 2:
        raise RuntimeError(f"expected two contact intervals, found {len(runs)}")
    begin = max(0, runs[0][0] - MARGIN)
    end = min(len(frames), runs[-1][-1] + MARGIN + 1)
    selected = []
    for window_index, raw in enumerate(frames[begin:end]):
        row = dict(raw)
        row["window_index"] = window_index
        row["source_index"] = begin + window_index
        selected.append(row)
    payload = {
        "schema": "apex-96hz-contact-window/v1",
        "source": str(SOURCE.relative_to(HERE.parents[2])),
        "source_sha256": digest(SOURCE),
        "sampling_hz": 96,
        "source_range_inclusive": [begin, end - 1],
        "contact_runs_source_indices": [[run[0], run[-1]] for run in runs],
        "frames": selected,
        "summary": source.get("summary", {}),
    }
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"frames": len(selected), "range": [begin, end - 1], "runs": payload["contact_runs_source_indices"]}))


if __name__ == "__main__":
    main()
