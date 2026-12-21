"""Pack the Helsinki-only subset of the measured Foundry Gaussian field."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / ".runtime/foundry/street/field.npz"


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with np.load(SOURCE, allow_pickle=False) as source:
        keep = source["source"] == 0
        packed = np.column_stack(
            (
                source["p"][keep],
                source["scale"][keep].astype(np.float32),
                source["q"][keep].astype(np.float32),
                source["rgb"][keep].astype(np.float32),
                source["a"][keep].astype(np.float32),
            )
        ).astype(np.float32)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    packed.tofile(args.output)
    report = {
        "schema": "parallax-helsinki-field-subset-v1",
        "source": str(SOURCE.relative_to(ROOT)),
        "source_sha256": digest(SOURCE),
        "output_sha256": digest(args.output),
        "gaussians": int(len(packed)),
        "source_id": 0,
        "attribution": "City of Helsinki, Helsinki 3D+ 2017",
        "license": "CC BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "data_url": "https://www.hel.fi/en/decision-making/information-on-helsinki/maps-and-geospatial-data/helsinki-3d",
    }
    args.output.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
