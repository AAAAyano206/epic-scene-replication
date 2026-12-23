"""Validate the three causal trials and create synchronized original/slow comparisons."""
from pathlib import Path
import hashlib
import json
import subprocess as sp

import cv2 as cv
import numpy as np


HERE = Path(__file__).resolve().parents[1]
G30 = HERE.parent / "g30-local"
OUT = HERE / "outputs"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*args: object) -> None:
    sp.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *map(str, args)], check=True)


def cut(name: str, source: Path) -> Path:
    target = OUT / f"{name}.mp4"
    run(
        "-threads", "2", "-i", source, "-vf", "crop=832:386:0:47:exact=1",
        "-frames:v", "120", "-an", "-c:v", "libx264", "-preset", "veryfast",
        "-threads", "2", "-crf", "14", "-pix_fmt", "yuv420p", "-movflags", "+faststart", target,
    )
    run(
        "-threads", "2", "-i", target, "-vf", "setpts=N/(6*TB)", "-r", "6",
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-threads", "2",
        "-crf", "14", "-pix_fmt", "yuv420p", "-movflags", "+faststart", OUT / f"{name}-slow.mp4",
    )
    return target


def panel(name: str, items: list[tuple[Path, str]]) -> None:
    width, height, header = 624, 290, 34
    caps = [cv.VideoCapture(str(path)) for path, _ in items]
    process = sp.Popen(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo",
            "-pix_fmt", "bgr24", "-s", f"{2 * width}x{2 * (height + header)}", "-r", "30", "-i", "-",
            "-an", "-c:v", "libx264", "-threads", "3", "-preset", "veryfast", "-crf", "14",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(OUT / f"{name}.mp4"),
        ],
        stdin=sp.PIPE,
    )
    for frame in range(120):
        canvas = np.full((2 * (height + header), 2 * width, 3), (27, 21, 17), np.uint8)
        for index, (cap, (_, label)) in enumerate(zip(caps, items)):
            ok, image = cap.read()
            assert ok
            x = width * (index % 2)
            y = (height + header) * (index // 2)
            canvas[y + header : y + header + height, x : x + width] = cv.resize(image, (width, height))
            cv.putText(canvas, label, (x + 13, y + 23), cv.FONT_HERSHEY_DUPLEX, 0.55, (225, 231, 206), 1, cv.LINE_AA)
            cv.putText(canvas, f"F{frame:03}  {frame / 30:.3f}s", (x + 474, y + 23), cv.FONT_HERSHEY_DUPLEX, 0.47, (215, 207, 198), 1, cv.LINE_AA)
        process.stdin.write(canvas.tobytes())
    process.stdin.close()
    assert process.wait() == 0
    for cap in caps:
        cap.release()
    run(
        "-threads", "2", "-i", OUT / f"{name}.mp4", "-vf", "setpts=N/(6*TB)", "-r", "6",
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-threads", "2",
        "-crf", "14", "-pix_fmt", "yuv420p", "-movflags", "+faststart", OUT / f"{name}-slow.mp4",
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    probe = json.loads((HERE / "probe.json").read_text())
    chosen = int(probe["selected_prefix"])
    names = [62, 70, chosen]
    movies = {}
    manifest = {}
    for prefix in names:
        source = HERE / "runs" / f"prefix-{prefix}.mp4"
        record = json.loads((HERE / "runs" / f"prefix-{prefix}.json").read_text())
        assert record["status"] == "completed"
        assert record["output_sha256"] == sha(source)
        assert record["parameters"]["seed"] == "9652242"
        movies[prefix] = cut(f"prefix-{prefix}", source)
        manifest[str(prefix)] = record
    base = G30 / "outputs" / "base.mp4"
    local = G30 / "outputs" / "local.mp4"
    panel(
        "compare",
        [
            (base, "BASE  /  NO LOCAL CHANGE"),
            (local, "G30  /  PREFIX 50"),
            (movies[62], "PROBE  /  PREFIX 62"),
            (movies[chosen], f"CALIBRATED  /  PREFIX {chosen}"),
        ],
    )
    (HERE / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
