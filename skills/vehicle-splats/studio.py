"""A full turn for each of three native, multi-view SH3 cars."""

from field import O, L, S, sha, log, draw
from scans import LENGTH, get_car, orbit
import numpy as np
import cv2, subprocess, time

cv2.setNumThreads(1)
CREDIT = "3DGS cars adapted from Beta Splatting Showcase / Neel Gajera, https://huggingface.co/neelgajera09/beta-splatting-showcase-models (CC BY 4.0 https://creativecommons.org/licenses/by/4.0/). Rescaled, posed and rendered for this study."


def writer(path, w, h, fps=24, audio=None):
    args = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{w}x{h}",
        "-r",
        str(fps),
        "-i",
        "pipe:0",
    ]
    if audio:
        args += [
            "-i",
            str(audio),
            "-map",
            "0:v",
            "-map",
            "1:a",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-ar",
            "48000",
            "-shortest",
        ]
    args += [
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-c:v",
        "libx264",
        "-threads",
        "4",
        "-preset",
        "medium",
        "-crf",
        "15",
        "-colorspace",
        "bt709",
        "-color_trc",
        "bt709",
        "-color_primaries",
        "bt709",
        "-movflags",
        "+faststart",
        "-metadata",
        "comment=" + CREDIT,
        str(path),
    ]
    return subprocess.Popen(args, stdin=subprocess.PIPE)


def finish(proc, path, frames):
    proc.stdin.close()
    assert proc.wait() == 0
    subprocess.run(
        ["ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-f", "null", "-"],
        check=True,
    )
    cap = cv2.VideoCapture(str(path))
    assert int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) == frames
    prev = None
    dif = []
    for i in range(frames):
        ok, x = cap.read()
        assert ok
        thumb = cv2.resize(x, (192, 108), interpolation=cv2.INTER_AREA)
        if prev is not None:
            dif.append(float(cv2.absdiff(prev, thumb).mean()))
        prev = thumb
    cap.release()
    assert min(dif) > 0
    return {
        "sha256": sha(path),
        "bytes": path.stat().st_size,
        "frames": frames,
        "adjacent_min": min(dif),
        "adjacent_peak": max(dif),
    }


def surface(v, cam, w, h, model, back):
    # Shade a continuous analytic cyclorama on the ground plane with a soft
    # footprint, then render the SH3 car straight from its source coordinates.
    ext = cam[:12].reshape(3, 4)
    eye = -ext[:, :3].T @ ext[:, 3]
    out = draw(v, w, h, cam)
    y, x = np.indices((h // 3, w // 3), dtype="f")
    d = (
        np.stack(
            [
                (3 * x + 1.5 - w / 2) / cam[12],
                (3 * y + 1.5 - h / 2) / cam[13],
                np.ones_like(x),
            ],
            axis=2,
        )
        @ ext[:, :3]
    )
    hit = eye - d * eye[1] / np.minimum(-0.001, d[:, :, 1:2])
    X, Z = hit[:, :, 0], hit[:, :, 2]
    a, b = 0.96, LENGTH[model] * 0.46
    r = (X / a) ** 4 + (Z / b) ** 4
    light = 1 - 0.68 * np.exp(-r * 0.95) - 0.22 * np.exp(-r * 0.16)
    for side in (-1, 1):
        for front in (-1, 1):
            light -= 0.21 * np.exp(
                -(
                    ((X - side * 0.85) / 0.24) ** 2
                    + ((Z - front * 0.30 * LENGTH[model]) / 0.45) ** 2
                )
            )
    base = back * cv2.resize(light, (w, h), interpolation=cv2.INTER_LINEAR)[:, :, None]
    im = out[:, :, :3] + base * (1 - out[:, :, 3:4])
    return np.uint8(np.clip(im * 255 + 0.5, 0, 255)), float(
        out[:, :, 3].sum() / (w * h)
    )


def run():
    w, h = 1152, 648
    frames = 96
    paths = []
    start = time.monotonic()
    name = O / "turntable.mp4"
    proc = writer(name, w, h)
    y, x = np.mgrid[-1 : 1 : h * 1j, -1 : 1 : w * 1j].astype("f")
    base = (
        0.126
        + 0.21 * np.exp(-1.5 * (x**2 + 1.12 * (y + 0.19) ** 2))
        + 0.086 * np.tanh(3 * y + 0.4)
    )[:, :, None] * np.array([0.96, 1.04, 1.12], "f")
    for k, n in enumerate(["dodge-durango", "toyota-camry", "chevy"]):
        v = get_car(n)
        for i in range(frames):
            u = i / frames
            angle = 2 * np.pi * u + 2.36
            cam = orbit(
                angle,
                w,
                h,
                distance=6.85 + 0.25 * np.cos(2 * angle),
                alt=1.68 + 0.62 * np.sin(2 * angle + 0.15),
                lens=0.982,
                look=0.79,
            )
            im, ratio = surface(v, cam, w, h, n, base)
            if i in (0, 24, 48, 72):
                cv2.imwrite(str(S / f"{n}-{i:02d}.jpg"), im[:, :, ::-1], [1, 95])
            proc.stdin.write(im.tobytes())
            paths.append(
                dict(frame=k * frames + i, asset=n, camera=cam, alpha_area=ratio)
            )
        print("asset", n, len(v), round(time.monotonic() - start, 2), flush=True)
    result = finish(proc, name, len(paths))
    result.update(cameras=paths, seconds=time.monotonic() - start)
    log(L / "studio.json", result)


if __name__ == "__main__":
    run()
