"""Ground-level continuous camera for secondary tempered-glass breakup."""

from __future__ import annotations

from pathlib import Path
import sys

from stage import Scene, ROOT, cv, filmout, np
from optic import curve, perspective


START = 1176
END = 1336
PREVIEW_FRAMES = (1176, 1188, 1196, 1205, 1218, 1234, 1243, 1248, 1254, 1264, 1292, 1335)


def main() -> None:
    preview = "--preview" in sys.argv
    path = ROOT.parents[1] / ".runtime/slipstream16-grains/stills" if preview else ROOT / "screen"
    path.mkdir(exist_ok=True, parents=True)
    size = (1920, 900)
    scene = Scene(size, ROOT / "assets", window=True)
    encoder = None if preview else filmout(path / "grains.mp4", 1280, 600, 24, "14", 2)

    for frame in range(START - 1, END):
        # Follow two measured secondary-impact clusters.  The first is centred
        # near (-5.6, 240.1), the second near (-3.3, 246.0).  The camera moves
        # continuously along the road at 9–14 cm height and never cuts.
        key = curve(
            [
                (START - 1, -4.86, 238.32, 0.105, -5.58, 240.05, 0.025, 24.0),
                (1208, -4.87, 239.05, 0.095, -5.55, 240.72, 0.025, 22.0),
                (1233, -4.34, 241.86, 0.105, -4.78, 243.38, 0.024, 23.0),
                (1250, -2.75, 244.05, 0.120, -3.34, 245.82, 0.025, 21.0),
                (1275, -2.58, 244.75, 0.135, -3.26, 246.26, 0.025, 23.0),
                (END, -2.42, 245.45, 0.145, -3.12, 246.69, 0.025, 25.0),
            ],
            frame,
        )
        eye = key[:3]
        aim = key[3:6]
        scene.cam[frame] = (eye, aim, key[6], perspective(eye, aim, key[6], 32 / 15))
        if frame < START or (preview and frame not in PREVIEW_FRAMES):
            continue
        raw = scene.render(frame).read(components=3, alignment=1)
        rgb = cv.resize(
            np.frombuffer(raw, "u1").reshape(900, 1920, 3)[::-1],
            (1280, 600),
            interpolation=cv.INTER_AREA,
        )
        if preview:
            cv.imwrite(str(path / f"{frame:04}.jpg"), rgb[:, :, ::-1], [cv.IMWRITE_JPEG_QUALITY, 96])
        else:
            assert encoder is not None
            encoder.stdin.write(rgb.data)

    if encoder is not None:
        encoder.stdin.close()
        assert encoder.wait() == 0


if __name__ == "__main__":
    main()
