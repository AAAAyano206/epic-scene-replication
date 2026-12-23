"""Crop paired outputs, export slow motion, a four-way panel and review sheet."""
from pathlib import Path
import subprocess as sp

import cv2 as cv
import numpy as np


HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "outputs"
NAMES = ("strict-base", "strict-local", "pinned-base", "pinned-local")
LABELS = ("STRICT CAUSAL / BASE", "STRICT CAUSAL / COLLISION", "PINNED RGB / BASE", "PINNED RGB / COLLISION")


def run(*args: object) -> None:
    sp.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *map(str, args)], check=True)


def slow(path: Path) -> None:
    run("-threads", "2", "-i", path, "-vf", "setpts=N/(6*TB)", "-r", "6", "-an", "-c:v", "libx264", "-preset", "veryfast", "-threads", "2", "-crf", "14", "-pix_fmt", "yuv420p", "-movflags", "+faststart", path.with_name(path.stem + "-slow.mp4"))


def main() -> None:
    OUT.mkdir(exist_ok=True)
    movies = []
    for name in NAMES:
        target = OUT / f"{name}.mp4"
        run("-threads", "2", "-i", HERE / "runs" / f"{name}.mp4", "-vf", "crop=832:386:0:47:exact=1", "-frames:v", "120", "-an", "-c:v", "libx264", "-preset", "veryfast", "-threads", "2", "-crf", "14", "-pix_fmt", "yuv420p", "-movflags", "+faststart", target)
        slow(target)
        movies.append(target)
    width, height, header = 624, 290, 34
    caps = [cv.VideoCapture(str(movie)) for movie in movies]
    target = OUT / "compare.mp4"
    process = sp.Popen(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{2 * width}x{2 * (height + header)}", "-r", "30", "-i", "-", "-an", "-c:v", "libx264", "-threads", "3", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(target)], stdin=sp.PIPE)
    selected = (31, 40, 49, 50, 60, 82, 110)
    sheet_height = round(2 * (height + header) * 1200 / (2 * width))
    sheet = np.zeros((sheet_height * len(selected), 1200, 3), np.uint8)
    for frame in range(120):
        panel = np.full((2 * (height + header), 2 * width, 3), (27, 21, 17), np.uint8)
        for index, (cap, label) in enumerate(zip(caps, LABELS)):
            ok, image = cap.read()
            assert ok
            x, y = width * (index % 2), (height + header) * (index // 2)
            panel[y + header : y + header + height, x : x + width] = cv.resize(image, (width, height))
            cv.putText(panel, label, (x + 12, y + 23), cv.FONT_HERSHEY_DUPLEX, 0.53, (225, 231, 206), 1, cv.LINE_AA)
            cv.putText(panel, f"F{frame:03} {frame / 30:.3f}s", (x + 486, y + 23), cv.FONT_HERSHEY_DUPLEX, 0.45, (214, 207, 198), 1, cv.LINE_AA)
        process.stdin.write(panel.tobytes())
        if frame in selected:
            row = selected.index(frame)
            sheet[row * sheet_height : (row + 1) * sheet_height] = cv.resize(panel, (1200, sheet_height))
    process.stdin.close()
    assert process.wait() == 0
    for cap in caps:
        cap.release()
    slow(target)
    cv.imwrite(str(OUT / "review.jpg"), sheet, [cv.IMWRITE_JPEG_QUALITY, 96])


if __name__ == "__main__":
    main()
