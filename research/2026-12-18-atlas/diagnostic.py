"""Raw versus culled SPZ projections. Black is transparent background."""

import subprocess
from pathlib import Path

import cv2
import numpy as np

from compare import DIR, band

cv2.setNumThreads(2)
root = Path(".runtime/atlas-splat")
with subprocess.Popen(
    [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        "1216x780",
        "-r",
        "24",
        "-i",
        "-",
        "-vf",
        "scale=out_color_matrix=bt709,format=yuv420p",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-c:v",
        "libx264",
        "-threads",
        "3",
        "-crf",
        "15",
        "-movflags",
        "+faststart",
        str(DIR / "geometry.mp4"),
    ],
    stdin=subprocess.PIPE,
) as pipe:
    for i in range(96):
        rows = []
        for view, label in [("", "主机位"), ("held-out-witness", "低机位")]:
            rows.append(
                band(
                    i,
                    label + "   /   左  原始高斯重建          右  按输入深度剔除悬空点",
                    not view,
                )
            )
            pair = []
            for variant in ("projected", "culled"):
                folder = root / variant / view
                name = f"{i:04d}.png"
                pixels = cv2.imread(str(folder / name))
                opacity = cv2.imread(str(folder / "alpha" / name), 0)
                rgb = np.rint(
                    pixels[:, :, ::-1] * (opacity[:, :, None].astype("f") / 255)
                ).astype("uint8")
                pair.append(cv2.resize(rgb, (608, 342), interpolation=cv2.INTER_AREA))
            rows.append(np.hstack(pair))
        pipe.stdin.write(np.vstack(rows).tobytes())
    pipe.stdin.close()
    assert pipe.wait() == 0
