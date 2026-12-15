"""Compare the aligned take with retained rejected frames and check exported snapshots."""

from field import S, O, L, D, load_ply, read, log, draw, color
from check import montage
from arcade import frame
import cv2, numpy as np


def run():
    stats = []
    for n in [62, 114]:
        meta = read(L / f"arcade-{n:03d}.json")
        packed = load_ply(O / f"arcade-{n:03d}.ply")
        assert len(packed) == meta["count"] == sum(meta["groups"])
        im = color(draw(packed, 1280, 640, np.asarray(meta["camera"], dtype="f")))
        src, row, _ = frame(n)
        diff = np.abs(im - src)
        assert diff.mean() < 0.0001
        stats.append(
            dict(
                frame=n,
                count=len(packed),
                mean_abs=float(np.mean(diff)),
                max_abs=float(diff.max()),
            )
        )
    log(L / "night-reload.json", stats)
    print(stats, flush=True)
    if (O / "arcade/191.png").exists():
        items = []
        for n in (19, 62, 114, 132, 147):
            for folder, lab in [("arcade", "配准前"), ("arcade-aligned", "配准后")]:
                path = O / f"{folder}/{n:03d}.png"
                rgb = cv2.imread(str(path))[:, :, ::-1]
                items.append((rgb, f"第 {n} 帧    /    " + lab))
        montage(items, S / "contact.jpg", 2, 600)
    if (D / "floating.png").exists():
        montage(
            [
                (cv2.imread(str(x))[:, :, ::-1], txt)
                for x, txt in [
                    (D / "floating.png", "旧版   /   缺少底盘，车顶悬空"),
                    (O / "arcade-aligned/191.png", "修订   /   补建底盘，地面配准"),
                ]
            ],
            S / "floor.jpg",
            2,
            660,
        )


if __name__ == "__main__":
    run()
