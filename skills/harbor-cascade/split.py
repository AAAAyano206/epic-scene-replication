"""Synchronized, half-speed comparison of two independently simulated worlds."""

from reel import OUT, LOG, read, write, sha
from audit_film import font
from finish_reel import grade
import subprocess, json
from PIL import Image, ImageDraw
import cv2

IDS = [*range(393, 422), 460]


def pictures(folder, source):
    receipts = OUT / folder / "receipts.jsonl"
    valid = {
        r["frame"]: r
        for r in map(json.loads, receipts.read_text().splitlines())
        if r["source_sha"] == source
        and r["spp"] == 6
        and r["width"] == 1280
        and r["shutter"] == 0.385
    }
    for i in IDS:
        path = receipts.parent / f"{i:04d}.png"
        assert sha(path) == valid[i]["sha256"]
        assert valid[i]["camera"] == ("rush" if i < 422 else "aftermath")
        yield Image.fromarray(grade(cv2.imread(str(path)), i)[:, :, ::-1])


def main():
    assert read(LOG / "final.json")["max_control_camera_deviation"] < 0.00001
    dst = OUT / "control.mp4"
    main = pictures("master", read(LOG / "locked.json")["sha"])
    other = pictures("counter", read(LOG / "control-locked.json")["sha"])
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        "1080x1140",
        "-r",
        "12",
        "-i",
        "pipe:",
        "-an",
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-c:v",
        "libx264",
        "-crf",
        "16",
        "-preset",
        "medium",
        "-threads",
        "3",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-movflags",
        "+faststart",
        "-metadata",
        "title=连锁 | 蓝色 SUV 去车复算",
        "-metadata",
        "comment=Map data © OpenStreetMap contributors. Tevy and Poly Haven (CC0).",
        str(dst),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for i, top, bottom in zip(IDS, main, other, strict=True):
            board = Image.new("RGB", (1080, 1140), "#0D1418")
            pen = ImageDraw.Draw(board)
            for j, (view, caption) in enumerate(
                [
                    (top, "保留蓝色 SUV    /    十车"),
                    (bottom, "移走蓝色 SUV 后重新求解    /    九车"),
                ]
            ):
                y = 16 + 555 * j
                pen.rectangle(
                    (28, y + 8, 34, y + 34), fill="#ecb26d" if j == 0 else "#87c1be"
                )
                pen.text((50, y), caption, font=font(28), fill="#e7eae6")
                stamp = f"原片 {i / 24:05.2f} 秒    " + (
                    "半速" if i < 422 else "停止画面"
                )
                pen.text(
                    (1047, y + 3), stamp, anchor="rt", font=font(23), fill="#bfcbcf"
                )
                board.paste(
                    view.resize((1024, 461), Image.Resampling.LANCZOS), (28, y + 57)
                )
            for _ in range(1 if i < 422 else 19):
                proc.stdin.write(board.tobytes())
        proc.stdin.close()
        assert proc.wait() == 0
    subprocess.run(
        ["ffmpeg", "-v", "error", "-xerror", "-i", str(dst), "-f", "null", "-"],
        check=True,
    )
    info = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(dst)]
        )
    )["streams"][0]
    assert info["nb_frames"] == "48" and float(info["duration"]) == 4.0
    write(
        LOG / "split.json",
        dict(
            sha=sha(dst),
            source_frames=IDS,
            playback_fps=12,
            last_hold_frames=19,
            seconds=4.0,
        ),
    )


if __name__ == "__main__":
    main()
