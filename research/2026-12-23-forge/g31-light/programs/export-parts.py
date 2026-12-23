"""Export 24 Hz full-frame material and view-angle conditions for H3."""
from pathlib import Path
import json
import sys
import numpy as np


def main(geometry: Path, output: Path) -> None:
    material = np.zeros((96, 624, 1344), "u1")
    view = np.zeros_like(material)
    counts = {}
    for frame in range(96):
        with np.load(geometry / f"{frame * 5:03}.npz") as item:
            roi = item["roi"]
            x, y = map(int, item["pos"])
        height, width = roi.shape[:2]
        material[frame, y:y + height, x:x + width] = roi[..., 0]
        view[frame, y:y + height, x:x + width] = roi[..., 1]
    for key in range(1, 5):
        counts[str(key)] = int((material == key).sum())
    np.savez_compressed(output / "parts-24hz.npz", material=material, view_angle=view)
    (output / "parts.json").write_text(json.dumps({
        "shape": list(material.shape),
        "dtype": "uint8",
        "arrays": {"material": "0 empty, 1 dark shell/underbody, 2 glass, 3 tyre, 4 white paint",
                   "view_angle": "0-255 view-normal proxy, valid where material is nonzero"},
        "counts": counts,
        "sampling": "480 physical frames sampled at indices 0,5,...,475",
    }, indent=2) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
