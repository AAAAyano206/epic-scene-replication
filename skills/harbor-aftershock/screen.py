"""Verify timed delivery, optical continuity and scene provenance from actual decoded media."""

from core import BASE, OUT, PREV, CACHE, LOG, ROOT, SOURCE, read, write, sha
from sequence import COUNT, shots, screen
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import cv2, json, subprocess, math, argparse, numpy as np

cv2.setNumThreads(2)
SHOTS = BASE / "shots"
TILES = OUT / "review"
TILES.mkdir(exist_ok=True)
MOVIE = OUT / "aftershock.mp4"


def font(size, cn=False):
    choices = (
        [
            "/System/Library/Fonts/Hiragino Sans GB.ttc",
            "/System/Library/Fonts/STHeiti Medium.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        ]
        if cn
        else [
            "/System/Library/Fonts/Menlo.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        ]
    )
    return ImageFont.truetype(next(p for p in choices if Path(p).exists()), size)


def page(name, items, n, w, head, sub):
    h = round(w * 0.45)
    tall = math.ceil(len(items) / n)
    W = 32 + (w + 8) * n + 24
    canvas = Image.new("RGB", (W, 112 + (h + 47) * tall + 20), "#101417")
    draw = ImageDraw.Draw(canvas)
    draw.text((30, 18), head, font=font(33, True), fill="#f3efe9")
    draw.text((31, 66), sub, font=font(19, True), fill="#aab6bc")
    for j, (title, frame, path) in enumerate(items):
        row, col = divmod(j, n)
        x = 32 + col * (w + 8)
        y = 111 + row * (h + 47)
        with Image.open(path) as im:
            canvas.paste(
                im.convert("RGB").resize((w, h), Image.Resampling.LANCZOS), (x, y)
            )
        draw.text(
            (x, y + h + 9),
            f"{frame:03d}   {frame / 24:05.2f}s",
            fill="#dda671",
            font=font(16),
        )
        draw.text((x + 145, y + h + 6), title, font=font(18, True), fill="#d9dee0")
    canvas.save(SHOTS / (name + ".jpg"), quality=94, subsampling=0)


def frames(src, ids, target):
    target.mkdir(exist_ok=True)
    v = cv2.VideoCapture(str(src))
    assert v.isOpened()
    for i in range(max(ids) + 1):
        ok, im = v.read()
        assert ok
        if i in ids:
            cv2.imwrite(str(target / f"{i:04d}.png"), im)
    v.release()


def montage(temp=False):
    dest = OUT / "grade" if temp else TILES
    pairs = [
        (35, "领跑车与驾驶舱"),
        (64, "黑车前脸与车身接缝"),
        (153, "前后碰撞与橱窗"),
        (187, "黄车撞上黑车"),
        (274, "翻滚、底盘与银车前脸"),
        (334, "事故后方的车流"),
    ]
    before = OUT / "before"
    frames(PREV / "outputs/breakaway.mp4", [i for i, _ in pairs], before)
    twin = [
        (ver + "  /  " + label, i, folder / f"{i:04d}.png")
        for i, label in pairs
        for ver, folder in [("上一版", before), ("本版", dest)]
    ]
    tests = [
        ("steel", 147, "折板悬在车壳外", "收窄折痕并随车头压缩"),
        ("rain", 35, "雾效让橱窗和玻璃冒出噪点", "只按距离处理建筑材质"),
        ("plate", 153, "车头车尾等距起伏", "机盖按斜折线隆起"),
        ("crossing-v1", 310, "压扁后裂纹悬空、侧街缺少店铺", "裂纹贴合玻璃，补全街角"),
        ("wide", 350, "升空后黑车滑出下边缘", "后撤机位保留事故位置"),
    ]
    picks = [
        (lab, i, path / f"{i:04d}.png")
        for k, i, l, r in tests
        for lab, path in [(l, OUT / k), (r, dest)]
    ]
    if temp:
        twin = [
            t
            for j in range(0, len(twin), 2)
            if twin[j + 1][2].exists()
            for t in twin[j : j + 2]
        ]
        picks = [
            t
            for j in range(0, len(picks), 2)
            if picks[j + 1][2].exists()
            for t in picks[j : j + 2]
        ]
    if twin:
        page(
            "vehicles",
            twin,
            2,
            696,
            "港城追逐   /   两版同一时刻",
            "左为上一版，右为《余震》。车身、照明、机位和周边车辆均有调整。",
        )
    picks = [
        v
        for j in range(0, len(picks), 2)
        if picks[j][2].exists()
        for v in picks[j : j + 2]
    ]
    if picks:
        page(
            "revisions",
            picks,
            2,
            650,
            "试拍与修订   /   退回的画面",
            "试拍在左，修订在右。帧号从 000 开始，标记时间按每秒 24 帧换算。",
        )
    if temp:
        return
    shots_list = [
        (9, "街口"),
        (35, "领跑"),
        (64, "追击"),
        (97, "闪避"),
        (116, "来不及了"),
        (137, "第一次接触"),
        (153, "银车被夹"),
        (175, "黑车横摆"),
        (187, "第二辆追车撞上"),
        (211, "后轮离地"),
        (242, "侧倾"),
        (250, "擦地"),
        (274, "弹起"),
        (310, "滑停"),
        (334, "封路"),
        (365, "脱身"),
    ]
    page(
        "film",
        [(c, i, dest / f"{i:04d}.png") for i, c in shots_list],
        4,
        464,
        "港城追逐   /   余震",
        "成片解码抽帧      16 秒     ·     14 个镜头     ·     384 帧     ·     1280 × 576",
    )
    names = [
        (35, "红车掠过"),
        (64, "黑车贴近"),
        (153, "两端受压"),
        (187, "第二次追撞"),
        (211, "后轮离地"),
        (250, "落地擦出火花"),
        (274, "翻覆"),
        (334, "后车避让"),
    ]
    page(
        "impact",
        [(c, i, dest / f"{i:04d}.png") for i, c in names],
        2,
        720,
        "港城追逐   /   余震",
        "同一条三维时间线，从红车闪开到黑车翻覆。",
    )
    for i in [35, 64, 153, 187, 211, 250, 274, 334, 350, 365]:
        with Image.open(dest / f"{i:04d}.png") as im:
            im.save(SHOTS / f"f{i:03d}.jpg", quality=95, subsampling=0)


def clipcheck():
    ff = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-i",
        str(MOVIE),
        "-map",
        "0:v:0",
        "-map",
        "0:a:0",
        "-f",
        "null",
        "-",
    ]
    subprocess.run(ff, check=True)
    stats = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_streams",
                "-show_format",
                "-of",
                "json",
                str(MOVIE),
            ]
        )
    )
    v, a = stats["streams"]
    assert (
        v["width"],
        v["height"],
        v["codec_name"],
        v["pix_fmt"],
        int(v["nb_frames"]),
        v["avg_frame_rate"],
    ) == (1280, 576, "h264", "yuv420p", 384, "24/1")
    assert (
        a["sample_rate"] == "48000" and a["channels"] == 2 and a["codec_name"] == "aac"
    )
    assert all(abs(float(k["duration"]) - 16) < 0.001 for k in [v, a, stats["format"]])
    loud = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-i",
            str(MOVIE),
            "-vn",
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stderr
    (LOG / "audio-check.txt").write_text(loud.split("Summary:")[-1])
    write(LOG / "probe.json", stats)
    capture = cv2.VideoCapture(str(MOVIE))
    means = []
    differences = []
    psnr = []
    last = None
    for i in range(384):
        ok, im = capture.read()
        assert ok and im.shape == (576, 1280, 3)
        cv2.imwrite(str(TILES / f"{i:04d}.png"), im, [cv2.IMWRITE_PNG_COMPRESSION, 1])
        gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        means.append(round(float(np.mean(gray)), 3))
        if i > 0:
            differences.append(round(float(np.mean(cv2.absdiff(gray, last))), 4))
        last = gray
        ref = cv2.imread(str(OUT / "grade" / f"{i:04d}.png"))
        psnr.append(round(cv2.PSNR(im, ref), 2))
    assert not capture.read()[0]
    capture.release()
    assert (
        min(means[:377]) > 12
        and max(means[:377]) < 242
        and min(differences[:376]) > 0.15
    )
    assert means[-1] < 2
    rec = dict(
        mean_gray=means, adjacent_mean_absolute_difference=differences, psnr_db=psnr
    )
    write(LOG / "decoded.json", rec)
    return dict(
        min_mean_gray_before_fade=min(means[:377]),
        min_adjacent_mad_before_fade=min(differences[:376]),
        mean_psnr_db=round(float(np.mean(psnr[:377])), 2),
        frames=384,
        seconds=16,
        ffmpeg_xerror="ok",
    )


def provenance():
    build = read(LOG / "aftershock.json")
    assert build["sha"] == sha(OUT / "aftershock.blend") and not build["external"]
    assert (
        not build["clearance"]["flagged"]
        and not build["traffic"]["audit"]["overlap_count"]
    )
    tracks = read(LOG / "traffic-motion.json")
    ctrl = read(LOG / "traffic-counterfactual.json")
    dynamics = {}
    for name, values in tracks["state"].items():
        v = np.asarray(values)
        a = np.diff(v[:, 2]) * tracks["rate"]
        yaw = v[:, 3]
        m = np.asarray(ctrl["state"][name])
        start = next(e["time"] for e in tracks["events"] if e["vehicle"] == name)
        dynamics[name] = dict(
            reaction_in_film_s=round(screen(start), 4),
            peak_deceleration=round(float(-a.min()), 4),
            peak_yaw_deg=round(float(np.rad2deg(abs(yaw)).max()), 3),
            speed_reduction_vs_control=round(float(np.max(m[:, 2] - v[:, 2])), 4),
            final_speed=values[-1][2],
            control_final_speed=round(float(m[-1, 2]), 3),
        )
        assert (
            dynamics[name]["peak_deceleration"] < 9
            and dynamics[name]["peak_yaw_deg"] < 24
        )
        if name.startswith("Queue"):
            assert not np.any(yaw)
    write(LOG / "drivers.json", dynamics)
    sources = [
        SOURCE,
        PREV / "outputs/mix.wav",
        PREV / "outputs/breakaway.mp4",
        PREV / "logs/simulation.json",
        CACHE / "hero.glb",
        CACHE / "hero-import.glb",
        CACHE / "muscle-car.glb",
        CACHE / "muscle-car-import.glb",
        *sorted(CACHE.glob("*.hdr")),
        *sorted(CACHE.glob("*_*.jpg")),
    ]
    write(
        LOG / "sources.json",
        {
            str(p.relative_to(ROOT)): dict(bytes=p.stat().st_size, sha256=sha(p))
            for p in sources
        },
    )
    return dynamics


def deliver():
    motion = provenance()
    spec = clipcheck()
    montage()
    history = {}
    for folder in sorted(OUT.glob("*/receipts.jsonl")):
        if folder.parent.name in ["grade", "crossing-v1"]:
            continue
        rows = list(map(json.loads, folder.read_text().splitlines()))
        history[folder.parent.name] = dict(
            count=len(rows), seconds=round(sum(x["seconds"] for x in rows), 3)
        )
    from selection import select, timeline

    records = select()
    plan = timeline()
    total = history.pop("touch")
    history["picture"]["count"] += total["count"]
    history["picture"]["seconds"] += total["seconds"]
    loss = history["picture"]["seconds"] - sum(r["seconds"] for r in records.values())
    history["replaced"] = dict(
        count=history["picture"]["count"] - COUNT, seconds=round(loss, 4)
    )
    history["picture"] = dict(
        count=COUNT, seconds=round(sum(r["seconds"] for r in records.values()), 4)
    )
    for i, r in records.items():
        expected = plan[i]["sha"]
        assert (
            sha(OUT / r["folder"] / f"{i:04d}.png") == r["sha256"]
            and r["source_sha"] == expected
        )
        assert r["width"] == 1280 and r["spp"] == 6 and r["shutter"] == 0.385
        assert r["camera"] == next(
            name for name, start, end, *_ in shots() if start <= i < end
        )
    assert len(set(r["sha256"] for r in records.values())) == 384
    write(LOG / "frames.json", [records[i] for i in range(COUNT)])
    files = {
        p.name: dict(
            path=str(p.relative_to(ROOT)), bytes=p.stat().st_size, sha256=sha(p)
        )
        for p in [
            MOVIE,
            OUT / "mix.wav",
            OUT / "aftershock.blend",
            OUT / "corner.blend",
            OUT / "plate-fix.blend",
            OUT / "sill-fix.blend",
            *sorted(SHOTS.glob("*.jpg")),
        ]
    }
    count = sum(r["count"] for k, r in history.items() if k != "picture")
    elapsed = round(sum(r["seconds"] for k, r in history.items() if k != "picture"), 3)
    report = dict(
        spec=spec,
        picture=history["picture"],
        development=dict(count=count, seconds=elapsed),
        receipts=history,
        files=files,
        peak_deceleration=max(m["peak_deceleration"] for m in motion.values()),
        control_stops=sum(m["control_final_speed"] < 0.3 for m in motion.values()),
    )
    write(LOG / "delivery.json", report)
    print(
        json.dumps(
            {k: v for k, v in report.items() if k not in ("receipts", "files")},
            ensure_ascii=False,
        ),
        files[MOVIE.name],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--inputs", action="store_true")
    args = parser.parse_args()
    if args.preview:
        montage(True)
    elif args.inputs:
        provenance()
    else:
        deliver()
