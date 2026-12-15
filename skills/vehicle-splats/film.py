"""Render and print the seven-second coast road study from PLY only."""

from field import L, O, S, sha, log, read
from crossing import frame, FOLDER, COUNT, WIDTH, HH
from studio import writer, finish
import numpy as np
import cv2, sys, time


def capture():
    start = time.monotonic()
    stats = []
    for i in range(COUNT):
        tic = time.monotonic()
        im, st, z = frame(i, pack=i in (35, 116))
        assert not st["missing"], (i, st["missing"])
        rgb = np.uint8(np.clip(im * 255 + 0.5, 0, 255))
        dest = FOLDER / f"{i:03d}.png"
        assert cv2.imwrite(str(dest), rgb[:, :, ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 2])
        if i in (0, 35, 64, 71, 73, 96, 116, 144, 161):
            depth = np.uint8(np.clip(6 / np.maximum(z, 0.2) * 150, 0, 255))
            cv2.imwrite(
                str(S / f"depth-{i:03d}.jpg"),
                cv2.applyColorMap(depth, cv2.COLORMAP_TURBO),
            )
        st.update(sha256=sha(dest), seconds=time.monotonic() - tic)
        stats.append(st)
        if not i % 12:
            print("FRAME", i, round(time.monotonic() - start, 2), flush=True)
    assert len(set(r["sha256"] for r in stats)) == COUNT
    log(L / "cameras.json", stats)
    print(
        "FINISH",
        len(stats),
        max(x["thin_fraction"] for x in stats),
        round(time.monotonic() - start, 2),
        flush=True,
    )


def encode():
    movie = O / "breakwater.mp4"
    proc = writer(movie, WIDTH, HH, audio=O / "breakwater.wav")
    rows = read(L / "cameras.json")
    for i in range(COUNT):
        path = FOLDER / f"{i:03d}.png"
        assert sha(path) == rows[i]["sha256"]
        img = cv2.imread(str(path)).astype("f") / 255
        # Small highlight bleed, slight contrast curve, exposure to black on exit.
        bloom = cv2.GaussianBlur(np.clip(img - 0.77, 0, 0.23), (0, 0), 5.8)
        f = 1 if i <= 158 else 0.5 + 0.5 * np.cos(np.pi * (i - 158) / 10)
        v = np.uint8(
            np.clip(
                ((img - 0.31) * 1.023 + 0.307 + bloom * 0.16) * f * 255 + 0.5, 0, 255
            )
        )
        proc.stdin.write(v[:, :, ::-1].tobytes())
    checks = finish(proc, movie, COUNT)
    checks.update(
        audio=sha(O / "breakwater.wav"),
        seconds=sum(a["seconds"] for a in rows),
        missing_pixels=sum(a["missing"] for a in rows),
        names=list(dict.fromkeys(a["shot"] for a in rows)),
    )
    log(L / "film.json", checks)
    print(checks)


if __name__ == "__main__":
    if "capture" in sys.argv:
        capture()
    if "encode" in sys.argv:
        encode()
