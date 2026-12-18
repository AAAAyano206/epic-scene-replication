"""Record geometric inputs and model source hashes without asset identifiers."""

import hashlib
import json

import numpy as np
from measure import AUDIT, HERE, JOBS, REPO, W, pose, sets


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    sources = []
    centres = []
    results = {}
    for name, i, kind, j in sets:
        if kind not in results:
            results[kind] = json.loads((JOBS / (kind + ".result.json")).read_text())[
                "frames"
            ]
        cam_rec = results[kind][j]["camera"]
        c = np.asarray(cam_rec["extrinsics"]["position"])
        centres.append(c)
        m, f = pose(name, i)
        assert abs(f - cam_rec["intrinsics"]["fx"]) < 0.01
        assert np.linalg.norm(c - m[:3, 3]) < 0.001
        fp = JOBS / (kind + "-rgb") / f"frames_{j:02}_image.jpg"
        sources.append(
            {
                "group": kind,
                "source_index": j,
                "frame": 1224 + int(i),
                "sha256": sha(fp),
                "camera_delta_m": round(float(np.linalg.norm(c - m[:3, 3])), 8),
            }
        )
    E = np.asarray([pose("dolly", i)[0][:3, 3] for i in range(96)])
    baseline = np.min(
        np.linalg.norm(E[:, None, :] - np.array(centres)[None, :, :], axis=2), axis=1
    )
    assert np.min(baseline) > 1
    paths = {name: sha(W / name / "poses.json") for name in ("low", "dolly")}
    paths["hero"] = sha(AUDIT / "cameras.json")
    source_stats = {
        "keys": paths,
        "dolly_nearest_input_camera_m": float(np.min(baseline)),
        "travel_m": float(np.sum(np.linalg.norm(np.diff(E, axis=0), axis=1))),
        "frame_interval": [1224, 1320],
        "camera_gate": [1280, 720],
        "crop_rows_exclusive": [80, 640],
        "static_input_sha256": sha(
            REPO / "research/2026-12-17-switchyard/physics/state.npz"
        ),
        "sources": sources,
    }
    (HERE / "inputs.json").write_text(json.dumps(source_stats, indent=2) + "\n")
    print(
        "New camera to closest texture source, m:",
        baseline.min(),
        "max camera error",
        max(s["camera_delta_m"] for s in sources),
    )


if __name__ == "__main__":
    main()
