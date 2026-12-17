"""Passenger-side 120 Hz inspection camera for the articulated driver response."""

from __future__ import annotations

import argparse
from pathlib import Path

from optic import perspective
from stage import ROOT, Scene, cv, filmout, np


START = 1080
END = 1560
SAMPLES = (1080, 1112, 1124, 1170, 1228, 1293, 1300, 1402, 1478, 1559)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--dst", type=Path)
    options = parser.parse_args()
    destination = options.dst or (
        ROOT.parents[1] / ".runtime/slipstream16-seats/response" if options.preview else ROOT / "screen"
    )
    destination.mkdir(exist_ok=True, parents=True)

    scene = Scene((1920, 900), ROOT / "assets")
    motion = scene.m
    encoder = None if options.preview else filmout(destination / "response.mp4", 1280, 600, 24, "14", 2)

    # Camera is rigidly attached near the passenger's shoulder.  Keeping it on
    # the body makes the delayed head/chest motion visible during the roll.
    local_eye = np.asarray((0.48, 0.47, 1.38))
    local_aim = np.asarray((-0.47, -0.01, 1.19))
    for frame in range(START - 1, END):
        position = motion["pos"][frame, 0]
        rotation = motion["rot"][frame, 0]
        eye = position + rotation @ local_eye
        aim = position + rotation @ local_aim
        # Lock both orientation and origin to the moving shell, including roll.
        pose = np.eye(4)
        pose[:3, :3] = rotation.T
        pose[:3, 3] = -rotation.T @ position
        lens = perspective(local_eye, local_aim, 44., 32/15)
        scene.cam[frame] = (eye, aim, 44., lens @ pose)
        if frame < START or (options.preview and frame not in SAMPLES):
            continue
        raw = scene.render(frame).read(components=3, alignment=1)
        rgb = np.frombuffer(raw, dtype="u1").reshape(900, 1920, 3)[::-1]
        rgb = cv.resize(rgb, (1280, 600), interpolation=cv.INTER_AREA)
        # A restrained shadow lift keeps the dark jacket and shoulder belt
        # distinguishable without adding a light that is absent in the scene.
        rgb = np.clip(rgb.astype(np.float32) * 1.035 + 3.0, 0.0, 255.0).astype(np.uint8)
        if options.preview:
            cv.imwrite(
                str(destination / f"{frame:04d}.jpg"), rgb[:, :, ::-1], [cv.IMWRITE_JPEG_QUALITY, 96]
            )
        else:
            encoder.stdin.write(rgb.data)
    if encoder is not None:
        encoder.stdin.close()
        assert encoder.wait() == 0


if __name__ == "__main__":
    main()
