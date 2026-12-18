"""Check two known landmarks in the exact primary and held-out projection pipelines."""

import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np

root = Path(".runtime/atlas-splat")
tests = []
for role in ["cameras", "held-out-witness-cameras"]:
    cam = json.loads(Path(f".runtime/atlas-depth/{role}.json").read_text())["frames"][
        28
    ]
    f = cam["camera"]["intrinsics"]["fx"]
    m = np.array(cam["cameraToWorld"])
    point = m @ [1, 0.5, -5, 1]
    world = np.array([point[0], -point[2], point[1]])
    view = (
        np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]) @ m[:3] @ np.diag([1, -1, -1, 1])
    )
    data = np.array([*world, 0.04, 0.04, 0.04, 1, 0, 0, 0, 0, 0, 0, 1], dtype="f")
    with tempfile.TemporaryDirectory() as folder:
        name = Path(folder) / "point.bin"
        data.tofile(name)
        command = " ".join(map(str, [f, *view.ravel()])) + "\n"
        pixels = subprocess.check_output(
            [root / "project", name], input=command.encode()
        )
    alpha = np.frombuffer(pixels, "uint8").reshape(720, 1280, 4)[:, :, 3].astype(float)
    pos = (
        np.array(
            [alpha.sum(axis=0) @ np.arange(1280), alpha.sum(axis=1) @ np.arange(720)]
        )
        / alpha.sum()
    )
    expected = np.array([639.5 + f / 5, 359.5 - f / 10])
    err = float(np.linalg.norm(pos - expected))
    assert err < 0.02
    tests.append(
        {
            "role": role,
            "expected": expected.tolist(),
            "measured": pos.tolist(),
            "error_px": err,
        }
    )
print(tests)
Path(__file__).with_name("landmarks.json").write_text(
    json.dumps(tests, indent=2) + "\n"
)
