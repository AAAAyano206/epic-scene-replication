"""Export the two causal experiments at original speed and five-times slow."""
from pathlib import Path
import subprocess as sp

import cv2 as cv
import numpy as np


HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "outputs"
NAMES = ("full-base", "full-local", "causal-base", "causal-local")
LABELS = (
    "FULL DECODER / BASE",
    "FULL DECODER / COLLISION",
    "CAUSAL DECODER / BASE",
    "CAUSAL DECODER / COLLISION",
)


def run(*args: object) -> None:
    sp.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *map(str, args)], check=True)


def slow(path: Path) -> None:
    run("-threads", "2", "-i", path, "-vf", "setpts=N/(6*TB)", "-r", "6",
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-threads", "2",
        "-crf", "14", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        path.with_name(path.stem + "-slow.mp4"))


def main() -> None:
    OUT.mkdir(exist_ok=True)
    movies = []
    for name in NAMES:
        target = OUT / f"{name}.mp4"
        run("-threads", "2", "-i", HERE / "runs" / f"{name}.mp4",
            "-vf", "crop=832:386:0:47:exact=1", "-frames:v", "120", "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-threads", "2",
            "-crf", "14", "-pix_fmt", "yuv420p", "-movflags", "+faststart", target)
        slow(target)
        movies.append(target)

    width, height, header = 624, 290, 34
    caps = [cv.VideoCapture(str(movie)) for movie in movies]
    target = OUT / "compare.mp4"
    process = sp.Popen([
        "ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo",
        "-pix_fmt", "bgr24", "-s", f"{2 * width}x{2 * (height + header)}",
        "-r", "30", "-i", "-", "-an", "-c:v", "libx264", "-threads", "3",
        "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(target),
    ], stdin=sp.PIPE)
    selected = (24, 32, 40, 48, 49, 50, 60, 82, 110)
    sheet_height = round(2 * (height + header) * 1200 / (2 * width))
    sheet = np.zeros((sheet_height * len(selected), 1200, 3), np.uint8)
    for frame in range(120):
        panel = np.full((2 * (height + header), 2 * width, 3), (27, 21, 17), np.uint8)
        for index, (cap, label) in enumerate(zip(caps, LABELS)):
            ok, image = cap.read()
            assert ok
            x = width * (index % 2)
            y = (height + header) * (index // 2)
            panel[y + header : y + header + height, x : x + width] = cv.resize(image, (width, height))
            cv.putText(panel, label, (x + 12, y + 23), cv.FONT_HERSHEY_DUPLEX,
                       0.53, (225, 231, 206), 1, cv.LINE_AA)
            cv.putText(panel, f"F{frame:03} {frame / 30:.3f}s", (x + 486, y + 23),
                       cv.FONT_HERSHEY_DUPLEX, 0.45, (214, 207, 198), 1, cv.LINE_AA)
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

    zero_names = ("zero-base", "zero-local")
    zero_labels = ("ZERO LOOKAHEAD / BASE", "ZERO LOOKAHEAD / COLLISION")
    zero_movies = []
    for name in zero_names:
        zero_target = OUT / f"{name}.mp4"
        run("-threads", "2", "-i", HERE / "runs" / f"{name}.mp4",
            "-vf", "crop=832:386:0:47:exact=1", "-frames:v", "120", "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-threads", "2",
            "-crf", "14", "-pix_fmt", "yuv420p", "-movflags", "+faststart", zero_target)
        slow(zero_target)
        zero_movies.append(zero_target)

    zero_caps = [cv.VideoCapture(str(movie)) for movie in zero_movies]
    zero_target = OUT / "zero-compare.mp4"
    zero_process = sp.Popen([
        "ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo",
        "-pix_fmt", "bgr24", "-s", f"{2 * width}x{height + header}",
        "-r", "30", "-i", "-", "-an", "-c:v", "libx264", "-threads", "3",
        "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(zero_target),
    ], stdin=sp.PIPE)
    zero_selected = (43, 48, 49, 50, 88)
    zero_sheet_height = round((height + header) * 1200 / (2 * width))
    zero_sheet = np.zeros((zero_sheet_height * len(zero_selected), 1200, 3), np.uint8)
    for frame in range(120):
        panel = np.full((height + header, 2 * width, 3), (27, 21, 17), np.uint8)
        for index, (cap, label) in enumerate(zip(zero_caps, zero_labels)):
            ok, image = cap.read()
            assert ok
            x = width * index
            panel[header : header + height, x : x + width] = cv.resize(image, (width, height))
            cv.putText(panel, label, (x + 12, 23), cv.FONT_HERSHEY_DUPLEX,
                       0.53, (225, 231, 206), 1, cv.LINE_AA)
            cv.putText(panel, f"F{frame:03} {frame / 30:.3f}s", (x + 486, 23),
                       cv.FONT_HERSHEY_DUPLEX, 0.45, (214, 207, 198), 1, cv.LINE_AA)
        zero_process.stdin.write(panel.tobytes())
        if frame in zero_selected:
            row = zero_selected.index(frame)
            zero_sheet[row * zero_sheet_height : (row + 1) * zero_sheet_height] = cv.resize(
                panel, (1200, zero_sheet_height)
            )
    zero_process.stdin.close()
    assert zero_process.wait() == 0
    for cap in zero_caps:
        cap.release()
    slow(zero_target)
    cv.imwrite(str(OUT / "zero-review.jpg"), zero_sheet, [cv.IMWRITE_JPEG_QUALITY, 96])


if __name__ == "__main__":
    main()
