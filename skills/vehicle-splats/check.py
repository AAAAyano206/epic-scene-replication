"""Independent reload of shot snapshots, deletion control and final decode."""

import cv2, subprocess, sys, json
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from field import L, O, S, load_ply, draw, read, sha, color, log
from studio import CREDIT
import crossing


def montage(items, path, cols, width):
    h = width // 2
    im = Image.new(
        "RGB",
        ((width + 12) * cols + 12, (h + 54) * ((len(items) + cols - 1) // cols) + 12),
        "#101419",
    )
    d = ImageDraw.Draw(im)
    font = ImageFont.truetype(
        "/System/Library/Fonts/Hiragino Sans GB.ttc", max(14, width // 30)
    )
    for j, (pic, txt) in enumerate(items):
        x, y = 12 + j % cols * (width + 12), 12 + j // cols * (h + 54)
        a = Image.fromarray(pic)
        a.thumbnail((width, h), Image.Resampling.LANCZOS)
        im.paste(a, (x, y))
        d.text((x + 4, y + h + 5), txt, font=font, fill="#dae5ee")
    im.save(path, quality=95, subsampling=0)


def reload():
    items = []
    stats = []
    for i, omit in [(35, "toyota-camry"), (116, "dodge-durango")]:
        meta = read(L / f"assembled-{i:03d}.json")
        v = load_ply(O / f"assembled-{i:03d}.ply")
        assert len(v) == meta["count"] == sum(meta["groups"].values())
        cache = draw(v, 1440, 720, np.array(meta["camera"], "f"))
        rgb = np.uint8(color(cache) * 255 + 0.5)
        original = cv2.imread(str(O / f"take/{i:03d}.png"))[:, :, ::-1]
        diff = np.abs(original.astype(float) - rgb)
        assert diff.mean() < 0.1
        rm, row, _ = crossing.frame(i, omit=omit)
        assert np.array_equal(row["eye_matrix_and_intrinsics"], meta["camera"])
        img = np.uint8(rm * 255 + 0.5)
        changed = np.max(cv2.absdiff(img, original), axis=2) > 12
        assert 0.0005 < changed.mean() < 0.4
        y, x = np.where(changed)
        st = dict(
            frame=i,
            omit=omit,
            packed_count=len(v),
            mean_8bit_error=diff.mean(),
            max_8bit_error=float(diff.max()),
            changed_pixels=int(changed.sum()),
            changed_fraction=changed.mean(),
            removed=len(v) - row["count"],
            affected_bbox=[int(x.min()), int(y.min()), int(x.max()), int(y.max())],
        )
        stats.append(st)
        print(st)
        items.extend(
            [
                (rgb, f"第 {i} 帧    /    从 PLY 重新渲染"),
                (
                    img,
                    "同一机位    /    "
                    + ("移走右侧银色轿车" if i == 35 else "移走左侧深色越野车"),
                ),
            ]
        )
    montage(items, S / "removal.jpg", 2, 758)
    log(L / "removal.json", stats)


def inspect(name, frames, expected, sz):
    path = O / (name + ".mp4")
    sig = sha(path)
    args = [
        "ffprobe",
        "-v",
        "error",
        "-show_format",
        "-show_streams",
        "-of",
        "json",
        str(path),
    ]
    info = json.loads(subprocess.check_output(args))
    video = info["streams"][0]
    assert int(video["nb_frames"]) == expected and video["avg_frame_rate"] == "24/1"
    assert (video["width"], video["height"]) == sz
    assert "Neel Gajera" in info["format"]["tags"]["comment"]
    if name != "turntable":
        audio = info["streams"][1]
        assert (
            audio["sample_rate"] == "48000"
            and audio["channels"] == 2
            and abs(float(audio["duration"]) - expected / 24) < 0.035
        )
        cmd = [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(path),
            "-vn",
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ]
        info["loudness"] = (
            subprocess.run(cmd, capture_output=True, check=True, text=True)
            .stderr.split("Summary:")[-1]
            .strip()
        )
    subprocess.run(
        ["ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-f", "null", "-"],
        check=True,
    )
    cap = cv2.VideoCapture(str(path))
    picks = []
    diff = []
    prev = None
    for i in range(expected):
        ok, a = cap.read()
        assert ok
        sm = cv2.resize(a, (240, 120), interpolation=cv2.INTER_AREA)
        if prev is not None:
            diff.append(float(cv2.absdiff(sm, prev).mean()))
        prev = sm
        if i in frames:
            picks.append(
                (
                    a[:, :, ::-1],
                    f"{i // 24:02d} 秒  {i % 24:02d} 帧     /     " + frames[i],
                )
            )
    assert not cap.read()[0]
    cap.release()
    assert min(diff) > 0
    if picks:
        montage(picks, S / f"{name}.jpg", 2, 667)
    print(name, sig, min(diff), info.get("loudness", ""))
    return dict(
        probe=info,
        sha256=sig,
        adjacent_min=min(diff),
        adjacent_max=max(diff),
        frames=expected,
    )


def join():
    path = O / "splat-reel.mp4"
    streams = "[0:v]setsar=1,setpts=PTS-STARTPTS[v0];[0:a]atrim=duration=7,asetpts=PTS-STARTPTS[a0];[1:v]scale=1440:720:flags=lanczos,setsar=1,setpts=PTS-STARTPTS[v1];[1:a]atrim=duration=8,asetpts=PTS-STARTPTS[a1];[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]"
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(O / "breakwater.mp4"),
            "-i",
            str(O / "arcade.mp4"),
            "-filter_complex",
            streams,
            "-map",
            "[v]",
            "-map",
            "[a]",
            "-r",
            "24",
            "-t",
            "15",
            "-c:v",
            "libx264",
            "-threads",
            "4",
            "-preset",
            "medium",
            "-crf",
            "15",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-movflags",
            "+faststart",
            "-colorspace",
            "bt709",
            "-color_trc",
            "bt709",
            "-color_primaries",
            "bt709",
            "-metadata",
            "comment=" + CREDIT,
            str(path),
        ],
        check=True,
    )
    d = {}
    d["turntable"] = inspect("turntable", {}, 288, (1152, 648))
    d["breakwater"] = inspect(
        "breakwater",
        {
            0: "海港街口",
            35: "银车切入",
            65: "前车逼近",
            73: "已撞状态切入",
            116: "后方车流",
            150: "车损近景",
        },
        168,
        (1440, 720),
    )
    d["arcade"] = inspect(
        "arcade",
        {
            3: "高架下",
            22: "追尾",
            64: "皮卡接触",
            88: "起翻",
            114: "路面接触",
            127: "车底转向镜头",
            154: "与轿车分离前",
            183: "落地滑行",
        },
        192,
        (1280, 640),
    )
    d["splat-reel"] = inspect(
        "splat-reel",
        {
            35: "海港  /  银车切入",
            116: "海港  /  两车碰撞组合",
            190: "夜景  /  追尾",
            233: "夜景  /  皮卡侧撞",
            280: "夜景  /  翻滚",
            351: "夜景  /  落地",
        },
        360,
        (1440, 720),
    )
    log(L / "delivery.json", d)


if __name__ == "__main__":
    if "reload" in sys.argv:
        reload()
    if "join" in sys.argv:
        join()
