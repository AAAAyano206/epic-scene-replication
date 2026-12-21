"""Fast interface and clearance checks for the unified vehicle assets."""
from __future__ import annotations

import json
from pathlib import Path

import cv2 as cv
import numpy as np

from kit import ROOT, spec, traffic, upgrade


def main() -> None:
    result = {}
    for name in ("van", "city_taxi", "yellow_taxi"):
        mesh = traffic(name)
        report = spec(name)
        assert mesh.dtype == np.float32 and mesh.shape[1] == 16 and len(mesh) % 3 == 0
        assert np.isfinite(mesh).all()
        assert set(np.unique(mesh[:, 6]).astype(int)) == set(range(5))
        assert abs(float(mesh[:, 2].min())) < 2e-4
        assert .30 <= report["wheel_radius_m"] <= .36
        result[name] = {"triangles": len(mesh)//3, "wheel_radius_m": report["wheel_radius_m"],
                        "ground_error_m": float(abs(mesh[:, 2].min()))}

    source = np.load(ROOT / ".runtime/recoil/models/pickup.npz")
    wheel = source["wheel"].astype(int)
    base = np.column_stack((source["vertices"], source["normals"], wheel, wheel,
                            source["mat"], source["centers"][wheel],
                            np.zeros((len(wheel), 4)))).astype("f4")
    hero = upgrade(base)
    assert np.array_equal(base, hero[:len(base)])
    added = hero[len(base):, :3]
    lamp_clearance = {}
    for material in (9, 10):
        lamp = source["vertices"][source["mat"] == material]
        nearest = min(np.sqrt(((added[i:i+256, None] - lamp[None])**2).sum(2)).min()
                      for i in range(0, len(added), 256))
        assert nearest > .075
        lamp_clearance[str(material)] = float(nearest)
    image = cv.imread(str(Path(__file__).parents[1] / "evidence/fleet-review.jpg"))
    assert image is not None and image.shape == (600, 1040, 3)
    result["hero"] = {"added_vertices": len(added), "lamp_clearance_m": lamp_clearance,
                      "original_vertices_unchanged": True}
    target = Path(__file__).parents[1] / "evidence/fleet-verify.json"
    target.write_text(json.dumps(result, indent=2) + "\n")
    print(target)


if __name__ == "__main__":
    main()
