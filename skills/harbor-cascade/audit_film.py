"""Check the actual stream rather than attributing a render log to the compressed film."""

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import cv2
from reel import BASE, LOG, OUT, COUNT, PREV, sha, read, write
from finish_reel import TARGET, verify_stream

SHOTS = BASE / "shots"
cv2.setNumThreads(1)


def font(size, cn=True):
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
    return ImageFont.truetype(next(x for x in choices if Path(x).exists()), size)


def sheet(name, title, subtitle, entries, cols=3, w=480):
    h = round(w * 0.45)
    sheet = Image.new(
        "RGB",
        (64 + cols * (w + 8) - 8, 114 + math.ceil(len(entries) / cols) * (h + 48) + 23),
        "#101518",
    )
    text = ImageDraw.Draw(sheet)
    text.text((31, 18), title, fill="#f2eee6", font=font(34))
    text.text((31, 66), subtitle, fill="#afb9bd", font=font(18))
    for j, (label, i, source) in enumerate(entries):
        x = 32 + j % cols * (w + 8)
        y = 114 + j // cols * (h + 48)
        im = Image.open(source).convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
        sheet.paste(im, (x, y))
        text.text(
            (x + 3, y + h + 10),
            f"{i / 24:05.2f}s",
            font=font(17, False),
            fill="#dfac69",
        )
        text.text((x + 102, y + h + 6), label, font=font(19), fill="#d8dee0")
    sheet.save(SHOTS / (name + ".jpg"), quality=94, subsampling=0)


def read_film(movie, extract):
    cap = cv2.VideoCapture(str(movie))
    changes = []
    light = []
    prev = None
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        i = len(light)
        if i in extract:
            cv2.imwrite(str(extract[i]), frame, [cv2.IMWRITE_JPEG_QUALITY, 96])
        small = cv2.resize(frame, (320, 144), interpolation=cv2.INTER_AREA)
        if prev is not None:
            changes.append((i, round(float(cv2.absdiff(small, prev).mean()), 3)))
        light.append(round(float(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).mean()), 3))
        prev = small
    cap.release()
    return changes, light


def verify():
    info = verify_stream(TARGET)
    write(LOG / "probe.json", info)
    seq = [
        ("港湾大道", 13),
        ("红车领跑", 38),
        ("黑车紧追", 66),
        ("变线", 98),
        ("来不及刹车", 115),
        ("追尾", 137),
        ("银车受挤", 148),
        ("黄车逼近", 173),
        ("侧撞", 190),
        ("后轮离地", 215),
        ("翻转", 233),
        ("车顶触地", 245),
        ("回弹", 276),
        ("侧滑", 303),
        ("逆向抢道", 324),
        ("撞上翻车", 343),
        ("蓝车再撞", 364),
        ("迎面相撞", 373),
        ("机盖脱落", 382),
        ("两列车汇合", 415),
        ("红车脱身", 437),
        ("路口堵塞", 461),
        ("撞击余波", 468),
        ("封路", 471),
    ]
    extra = [
        147,
        374,
        417,
        450,
        453,
        475,
        128,
        376,
        395,
        418,
        221,
        240,
        410,
        416,
        387,
        244,
        13,
        218,
        229,
        236,
        135,
        138,
        230,
        239,
        377,
        382,
        391,
    ]
    files = {i: SHOTS / f"f{i:03d}.jpg" for i in set([i for _, i in seq] + extra)}
    changes, light = read_film(TARGET, files)
    assert len(light) == COUNT and all(p.exists() for p in files.values())
    assert min(light[:-9]) >= 10 and not any(d == 0 for _, d in changes)
    atlas = read(LOG / "frames.json")
    markers = [
        i for i in range(1, COUNT) if atlas[i]["camera"] != atlas[i - 1]["camera"]
    ]
    changes = dict(changes)
    stats = dict(
        video=sha(TARGET),
        decoded=len(light),
        shots=1 + len(markers),
        cut_frames=markers,
        changes_at_cuts=[changes[i] for i in markers],
        lowest_mean_luma=min(light[:-9]),
        adjacent_duplicates=[i for i, v in changes.items() if not v],
        largest_inshot_differences=sorted(
            [(i, v) for i, v in changes.items() if i not in markers],
            key=lambda e: -e[1],
        )[:12],
    )
    write(LOG / "delivery.json", stats)
    write(LOG / "decoder.json", dict(luma=light, change=changes))
    entries = [(title, i, files[i]) for title, i in seq]
    sheet(
        "film",
        "港城追逐  /  连锁",
        "成片解码抽帧     ·     20 秒     ·     24 帧/秒     ·     1280 × 576",
        entries,
        4,
        422,
    )
    sheet(
        "chain",
        "路口的两条碰撞链",
        "六辆新增事故车与原先四辆事故车共同求解。时间取自导出的影片。",
        [entries[i] for i in (14, 15, 16, 17, 18, 19, 20, 21)],
        2,
        576,
    )
    olds = {i: OUT / f"before-{i}.jpg" for i in (66, 147, 245, 343)}
    read_film(PREV / "outputs/aftershock.mp4", olds)
    comparisons = []
    for i, label in [
        (66, "黑车追拍"),
        (147, "银车前后受挤"),
        (245, "车顶触地"),
        (343, "对向车流卷入"),
    ]:
        comparisons.extend(
            [("上一版  /  " + label, i, olds[i]), ("本版  /  " + label, i, files[i])]
        )
    sheet(
        "compare",
        "同一播放时刻  /  两版追车",
        "左为《余震》，右为《连锁》。后段已重新变速，播放时刻相同，事故进度不同。",
        comparisons,
        2,
        590,
    )
    fail = []
    for i, folder, before, after in [
        (147, "picture", "首版橱窗和机位", "补陈列、调整取景"),
        (376, "draft", "吸能结构被自身阻挡", "允许车头压溃，机盖分离"),
        (410, "draft", "后车保持原车形", "后方车列受撞"),
    ]:
        p = OUT / folder / f"{i:04d}.png"
        if p.exists():
            fail.extend([(before, i, p), (after, i, files[i])])
    sheet(
        "revisions",
        "试渲返工  /  车身与街道",
        "左为试渲，右为成片。两侧采样、调色和部分机位不同。",
        fail,
        2,
        556,
    )
    angles = []
    for i, caption, decision, chosen in [
        (135, "银车外侧", "车门后望", True),
        (230, "黑车外侧", "随车翻转", True),
        (377, "街边平视", "俯拍机盖脱离", True),
        (450, "路口俯视", "钟楼反打", False),
    ]:
        for variant, title, picked in [
            ("master", caption, not chosen),
            ("additional", decision, chosen),
        ]:
            angles.append(
                (
                    title + ("  ·  入片" if picked else "  ·  舍弃"),
                    i,
                    OUT / variant / f"{i:04d}.png",
                )
            )
    sheet(
        "angles",
        "机位选择  /  同时刻试拍",
        "左为原机位，右为补拍。均取自调色前的三维原始帧。",
        angles,
        2,
        556,
    )
    if (OUT / "counter/0416.png").exists():
        from finish_reel import grade

        pairs = []
        for index in [410, 416, 460]:
            for folder, caption in [
                ("master", "完整车流"),
                ("counter", "拿掉蓝色 SUV 后重新求解"),
            ]:
                fn = OUT / folder / f"{index:04d}.png"
                p = OUT / f"{folder}-{index}.jpg"
                cv2.imwrite(
                    str(p),
                    grade(cv2.imread(str(fn)), index),
                    [cv2.IMWRITE_JPEG_QUALITY, 96],
                )
                pairs.append((caption, index, p))
        sheet(
            "control",
            "蓝色 SUV 改变了谁的运动？",
            "固定主机位与时间。对照黄车、翻倒的黑车，以及对向车列被推回的位置。",
            pairs,
            2,
            610,
        )
    print(stats)


if __name__ == "__main__":
    verify()
