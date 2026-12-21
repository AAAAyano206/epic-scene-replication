"""Fetch pinned CC0 GLBs, decode them and validate the renderer interface."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess as sp
from pathlib import Path
from urllib.request import urlopen

import numpy as np

from kit import CACHE, TRAFFIC, ROOT, spec, traffic, upgrade


SOURCES = {
    "delivery-van": ("https://tevy.dev/models/delivery-van/v1/lod0.glb",
                     "1d76ab54664f2762964e80972229297078a1a3756e3d202e6b7cc020af08afab"),
    "city-taxi": ("https://tevy.dev/models/city-taxi/v1/lod0.glb",
                  "26f1e267a4e622b10751e32a453d9e88def4a320851db6738d5f851d15613c20"),
    "yellow-taxi": ("https://tevy.dev/models/yellow-taxi/v1/lod0.glb",
                    "6d114a2a0ea32bd8334336012c6f436a3b4f88665f4112779049166172c28377"),
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    decoder = Path(__file__).with_name("decode.js")
    node_path = ROOT / ".runtime/harbor/unpack/node_modules"
    env = dict(os.environ, NODE_PATH=str(node_path))
    report = {}
    for stem, (url, expected) in SOURCES.items():
        source = CACHE / f"{stem}.glb"
        if not source.is_file():
            source.write_bytes(urlopen(url, timeout=60).read())
        if digest(source) != expected:
            raise ValueError(f"source hash changed: {stem}")
        decoded = CACHE / f"{stem}-plain.glb"
        sp.run(["node", decoder, source, decoded], env=env, check=True)
    for key in TRAFFIC:
        data = traffic(key)
        if sorted(np.unique(data[:, 6]).astype(int)) != [0, 1, 2, 3, 4]:
            raise ValueError(f"missing independent wheels: {key}")
        report[key] = spec(key)
        stem = TRAFFIC[key].removesuffix("-plain.glb")
        report[key]["source_sha256"] = digest(CACHE / f"{stem}.glb")
        report[key]["decoded_sha256"] = digest(CACHE / TRAFFIC[key])
    source = np.load(ROOT / ".runtime/recoil/models/pickup.npz")
    wheel = source["wheel"].astype(int)
    base = np.column_stack((source["vertices"], source["normals"], wheel, wheel,
                            source["mat"], source["centers"][wheel],
                            np.zeros((len(wheel), 4)))).astype("f4")
    hero = upgrade(base)
    report["hero"] = {
        "source_vertices": len(base), "upgraded_vertices": len(hero),
        "added_vertices": len(hero) - len(base),
        "bounds_min": hero[:, :3].min(0).tolist(),
        "bounds_max": hero[:, :3].max(0).tolist(),
        "wheel_vertices_unchanged": bool(np.array_equal(base[wheel > 0], hero[:len(base)][wheel > 0])),
    }
    Path(__file__).with_name("assets.json").write_text(json.dumps(report, indent=2) + "\n")
    np.savez_compressed(CACHE / "cache.npz", **{key: traffic(key) for key in TRAFFIC})
    print(json.dumps({key: value["triangles"] if key != "hero" else value["added_vertices"]
                      for key, value in report.items()}))


if __name__ == "__main__":
    main()
