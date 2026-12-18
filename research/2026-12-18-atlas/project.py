import json
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np

root = Path(".runtime/atlas-splat")
culled = "--cull" in sys.argv
if culled:
    sys.argv.remove("--cull")
out = root / ("culled" if culled else "projected")
cv2.setNumThreads(2)
with subprocess.Popen(
    [root / "project", root / ("culled.bin" if culled else "points.bin")],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
) as p:
    for role, folder in [
        ("cameras", out),
        ("held-out-witness-cameras", out / "held-out-witness"),
    ]:
        (folder / "alpha").mkdir(exist_ok=True, parents=True)
        cams = json.loads(Path(".runtime/atlas-depth/" + role + ".json").read_text())[
            "frames"
        ]
        for i in map(int, sys.argv[1:]) if len(sys.argv) > 1 else range(96):
            t = time.time()
            row = cams[i]
            xyz = (
                np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]])
                @ np.array(row["cameraToWorld"])[:3]
                @ np.diag([1, -1, -1, 1])
            )
            p.stdin.write(
                (
                    " ".join(
                        map(str, [row["camera"]["intrinsics"]["fx"], *xyz.ravel()])
                    )
                    + "\n"
                ).encode()
            )
            p.stdin.flush()
            frame = np.frombuffer(p.stdout.read(1280 * 720 * 4), np.uint8).reshape(
                720, 1280, 4
            )
            name = f"{i:04d}.png"
            assert cv2.imwrite(str(folder / name), frame[:, :, 2::-1])
            assert cv2.imwrite(str(folder / "alpha" / name), frame[:, :, 3])
            print(
                role,
                i,
                round(time.time() - t, 2),
                round(frame[:, :, 3].mean(), 1),
                flush=True,
            )
    p.stdin.close()
    assert p.wait() == 0
