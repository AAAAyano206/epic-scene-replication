#!/usr/bin/env python3
"""Build the self-contained, offline WebGL2 vehicle-splat inspector."""

from __future__ import annotations

import base64
import gzip
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUTPUT = ROOT / "research/2026-12-14-vehicle-splats/outputs/inspect.html"

sys.path.insert(0, str(HERE))
from field import K0, sha  # noqa: E402
from scans import get_car  # noqa: E402

ASSETS = (
    ("dodge-durango", "Dodge Durango", "黑色 SUV"),
    ("toyota-camry", "Toyota Camry", "银色轿车"),
    ("chevy", "Chevrolet Colorado", "蓝色皮卡"),
)


def encode(name: str, title: str, role: str) -> dict[str, object]:
    splats = get_car(name)
    # Store the 45 directional coefficients separately at half precision.
    packed = splats[:, :14].copy()
    packed[:, 11:14] = packed[:, 11:14] * K0 + 0.5
    packed = np.ascontiguousarray(packed.astype("<f4"))
    compressed = gzip.compress(packed.tobytes(), compresslevel=9, mtime=0)
    sh = gzip.compress(splats[:, 14:].astype("<f2").tobytes(), compresslevel=2, mtime=0)
    bounds = np.percentile(packed[:, :3], [0.1, 99.9], axis=0)
    return {
        "id": name,
        "title": title,
        "role": role,
        "count": len(packed),
        "stride": 14,
        "sh": base64.b64encode(sh).decode("ascii"),
        "bounds": bounds.tolist(),
        "sourceSha256": sha(ROOT / f".runtime/splats/{name}.ply"),
        "gzipBase64": base64.b64encode(compressed).decode("ascii"),
    }


def main() -> None:
    template = (HERE / "viewer.html").read_text()
    payload = json.dumps([encode(*asset) for asset in ASSETS], separators=(",", ":"))
    document = template.replace("__ASSET_JSON__", payload)
    assert "__ASSET_JSON__" not in document
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(document)
    print(
        json.dumps(
            {
                "path": str(OUTPUT),
                "bytes": OUTPUT.stat().st_size,
                "sha256": sha(OUTPUT),
                "assets": [{"id": a[0], "count": len(get_car(a[0]))} for a in ASSETS],
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
