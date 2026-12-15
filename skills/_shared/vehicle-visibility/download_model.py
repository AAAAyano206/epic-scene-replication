#!/usr/bin/env python3
"""Download the pinned OpenCV Zoo YOLOX INT8 model after verifying its digest."""

from __future__ import annotations

import argparse
import hashlib
import os
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

MODEL_URL = (
    "https://github.com/opencv/opencv_zoo/raw/main/models/"
    "object_detection_yolox/object_detection_yolox_2022nov_int8bq.onnx"
)
MODEL_SHA256 = "dcaae0aaa2fea4167f89235ee340eb869d3707b25712218d4c7ce921ac90e2ba"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parent / ".runtime/yolox.onnx",
    )
    args = parser.parse_args()
    output = args.output.resolve()
    if output.is_file() and sha256(output) == MODEL_SHA256:
        print(output)
        return

    output.parent.mkdir(parents=True, exist_ok=True)
    request = Request(MODEL_URL, headers={"User-Agent": "vehicle-visibility/1"})
    descriptor, temporary = tempfile.mkstemp(prefix=".yolox-", dir=output.parent)
    try:
        with (
            os.fdopen(descriptor, "wb") as target,
            urlopen(request, timeout=30) as source,
        ):
            while block := source.read(1024 * 1024):
                target.write(block)
            target.flush()
            os.fsync(target.fileno())
        candidate = Path(temporary)
        actual = sha256(candidate)
        if actual != MODEL_SHA256:
            raise RuntimeError(f"model checksum mismatch: {actual}")
        candidate.replace(output)
    finally:
        Path(temporary).unlink(missing_ok=True)
    print(output)


if __name__ == "__main__":
    main()
