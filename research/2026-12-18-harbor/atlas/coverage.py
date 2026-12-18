"""Publishable geospatial audit. No images or assets from the vendor enter the video."""

import hashlib
import json
import os
import subprocess
import time

import cv2 as cv
import numpy as np
from measure import HERE, W, fwd, get, pose, run, sets, shape
from PIL import Image, ImageDraw, ImageFont

os.environ["VARIANT"] = "1"
fontpath = os.getenv("CJK_FONT", "/System/Library/Fonts/STHeiti Medium.ttc")


def font(size):
    return ImageFont.truetype(fontpath, size)


F0 = font(26)
F1 = font(22)
F2 = font(17)
CREAM = (235, 242, 246)
MINT = (78, 212, 181)
INK = (14, 26, 35)
SUB = (160, 184, 202)
AMBER = (245, 120, 65)
W0 = 1440
H0 = 840


def baredata():
    rig = np.zeros((len(sets), 13), "f")
    depth = np.empty(shape, "f")
    masks = np.empty(shape, "uint8")
    for row, (name, i, unused, j) in enumerate(sets):
        a, fx = pose(name, i)
        rig[row, :12] = (np.linalg.inv(a)[:3] * fwd[:, None]).flatten()
        rig[row, 12] = fx
        masks[row], depth[row] = get(name, i)
    # Deliberately allocate a zero-filled input. No provider frame is opened.
    return rig, np.zeros(shape + (3,), "uint8"), depth, masks


def paint(i, active, b, prior, final, r):
    img = Image.new("RGB", (W0, H0), INK)
    draw = ImageDraw.Draw(img)
    draw.rectangle((26, 22, 30, 51), fill=MINT)
    draw.text((44, 20), "双索  /  新机位建筑覆盖检查", font=F0, fill=CREAM)
    draw.text(
        (W0 - 26, 24),
        f"{51 + i / 24:.3f} s     /     {i + 1:02d} · 96",
        font=F1,
        fill=CREAM,
        anchor="rt",
    )
    z = get("dolly", i)[1][80:640]
    dark = 1.0 / (1.0 + z / 60.0)
    tone = np.clip(0.8 + dark * 0.24, 0, 1)
    shade = np.zeros((*b.shape, 3), "f")
    shade[:] = [40, 56, 69]
    shade[active] = [76, 93, 105]
    shade[b & prior] = [189, 211, 219]
    shade[b & ~prior & final] = MINT
    shade[b & ~final] = AMBER
    shade *= tone[:, :, None]
    # Give the original mesh a subtle silhouette at measured depth changes.
    L = cv.dilate(z, np.ones((3, 3), "uint8")) - cv.erode(z, np.ones((3, 3), "uint8"))
    shade[L > np.maximum(1.0, z * 0.05)] *= 0.68
    shade[(~active)] = [29, 48, 62]
    img.paste(Image.fromarray(np.uint8(shade)).resize((1408, 616)), (16, 70))
    labels = [
        ("主机位原覆盖", CREAM, 100 * r["building_24"]),
        ("补充后新增", MINT, 100 * (r["building_44"] - r["building_24"])),
        ("仍缺失", AMBER, 100 * (1 - r["building_44"])),
    ]
    for x, (label, col, k) in zip((35, 406, 775), labels):
        draw.rectangle((x, 710, x + 18, 728), fill=col)
        draw.text((x + 29, 706), f"{label}  {k:05.2f}%", font=F1, fill=col)
    draw.text(
        (1408, 706),
        f"合计  {100 * r['building_44']:.2f}%",
        font=F1,
        fill=CREAM,
        anchor="rt",
    )
    draw.text(
        (35, 756),
        "独立移动机位   /   镜头 24 mm   ·   相机高度 %.2f m   ·   仅统计立面可投影面积，不代表视觉质量或实拍通过率。"
        % (3.45 + 0.24 * i / 24),
        font=F2,
        fill=SUB,
    )
    draw.text(
        (35, 794),
        "以同一街区的深度、建筑遮罩和相机位置重建可见性。灰色为道路、树木及其他非建筑区域。",
        font=F2,
        fill=SUB,
    )
    return np.asarray(img)


def main():
    tic = time.monotonic()
    inputs = baredata()
    output = HERE / "coverage.mp4"
    temp = W / "coverage.mp4"
    proc = subprocess.Popen(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-nostdin",
            "-y",
            "-f",
            "rawvideo",
            "-r",
            "24",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{W0}x{H0}",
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
            "-vcodec",
            "libx264",
            "-threads",
            "2",
            "-crf",
            "14",
            "-preset",
            "fast",
            "-movflags",
            "+faststart",
            str(temp),
        ],
        stdin=subprocess.PIPE,
    )
    rows = json.loads((HERE / "masked.json").read_text())["per_frame"]
    for i in range(96):
        _, active, b, prior, final, r = run(inputs, "dolly", i)
        assert all(r[k] == rows[i][k] for k in r)
        image = paint(i, active, b, prior, final, r)
        proc.stdin.write(image.tobytes())
        if i in (0, 28, 49, 95):
            cv.imwrite(
                str(W / f"public-{i:02}.jpg"),
                cv.resize(cv.cvtColor(image, cv.COLOR_RGB2BGR), (900, 525)),
            )
    proc.stdin.close()
    assert proc.wait() == 0
    hashes = []
    c = cv.VideoCapture(str(temp))
    assert c.get(cv.CAP_PROP_FPS) == 24
    while True:
        ok, p = c.read()
        if not ok:
            break
        assert p.shape == (840, 1440, 3)
        hashes.append(hashlib.sha256(p.tobytes()).hexdigest())
    c.release()
    assert len(set(hashes)) == len(hashes) == 96
    temp.replace(output)
    report = {
        "file": output.name,
        "size": [W0, H0],
        "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "frames": len(hashes),
        "fps": 24,
        "length_s": 4,
        "distinct_decoded_frames": len(set(hashes)),
        "provider_pixels_loaded": False,
        "masked_metric_equality": True,
        "elapsed_s": round(time.monotonic() - tic, 1),
    }
    (HERE / "coverage.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)


if __name__ == "__main__":
    main()
