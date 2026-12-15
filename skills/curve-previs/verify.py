"""Confirm all rendered layers, camera invariance and framewise geometry without submitting jobs."""

import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from layout import LANE, H, N, W

repo = Path(__file__).resolve().parents[2]
dev = repo / "research/2026-12-14-curve-previs"
scale = repo / "research/2026-12-14-curve-scale"


def read(p):
    return json.loads(p.read_text())


def verify(d, name, wide=False):
    scene = read(d / "logs" / ("high-scene.json" if wide else "chase-scene.json"))
    report = read(d / "logs" / f"{name}-check.json")
    n = report["vehicles"]
    out = d / "outputs" / name
    assert (
        report["frames"] == N
        and report["min_edge_margin"] > 0
        and report["min_area_px"] > 0
    )
    assert report["max_tire_error_m"] < 0.001 and scene["max_actor_error_m"] < 0.001
    assert report["min_separation_m"] > 0
    assert (
        hashlib.sha256((d / "outputs" / f"{name}.mp4").read_bytes()).hexdigest()
        == report["video_sha256"]
    )
    assert [f["frame"] for f in scene["frames"] if abs(f["gap_m"]) < 0.0001] == [72]
    assert all(abs(f["gap_m"] - 4) < 0.0001 for f in scene["frames"][120:])
    sums = {k: hashlib.sha256() for k in report["passes"]}
    for i, f in enumerate(scene["frames"]):
        mats = {}
        for k, fingerprint in sums.items():
            png = (out / k / f"{i:03d}.png").read_bytes()
            fingerprint.update(png)
            if k in ("depth", "id"):
                mats[k] = cv2.imdecode(np.frombuffer(png, dtype="u1"), -1)
        ids = mats["id"]
        depth = mats["depth"]
        assert ids.shape == depth.shape == (H, W)
        assert depth.dtype == np.uint16 and np.all(depth[ids > 0] > 0)
        assert set(np.unique(ids)) == set(range(n + 1))
        for actor, meta in zip(f["cars"][:n], scene["fleet"][:n]):
            assert actor["id"] == meta["id"] and actor["d"] == meta["lane"] * LANE
            assert (
                abs(actor["s"] - scene["frames"][i - 1]["cars"][actor["id"] - 1]["s"])
                < 1.1
                or i == 0
            )
    assert {k: v.hexdigest() for k, v in sums.items()} == report["passes"]
    print(
        name,
        n * N,
        "id observations; geometry, depth, contact and pass hashes OK",
        flush=True,
    )


if __name__ == "__main__":
    cv2.setNumThreads(2)
    verify(dev, "chase")
    for n in [3, 5, 10, 20]:
        verify(scale, "high-" + str(n), True)
    base = read(dev / "logs/chase-check.json")
    repeat = read(dev / "logs/repeat-check.json")
    assert (
        base["passes"] == repeat["passes"]
        and base["video_sha256"] == repeat["video_sha256"]
    )
    for f, g in zip(
        read(dev / "logs/chase-scene.json")["frames"],
        read(scale / "logs/high-scene.json")["frames"],
    ):
        assert f["cars"] == g["cars"][:3]
    print("Exact repeat. Unchanged front three vehicle trajectories confirmed.")
