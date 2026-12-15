"""Measure coverage and surface proximity on retargeted splats, independent of image colors."""

from arcade import TIMES, lens, actor, HEIGHT, DATA, SOLVE
from field import L, log
import numpy as np
from scipy.spatial import cKDTree


def measure():
    rows = []
    contacts = []
    targets = [
        (j, min(range(len(TIMES)), key=lambda i: abs(TIMES[i] - e["at"])))
        for j, e in enumerate(SOLVE["events"])
        if e["at"] <= TIMES[-1]
        and "black" in e["pair"]
        and all(k in DATA or k == "road" for k in e["pair"])
    ]
    for i, t in enumerate(TIMES):
        eye, cam = lens(i)
        car, root, R, v, delta = actor("black", eye, t)
        xyz = car[car[:, 3] > 0.1, :3]
        ex = cam[:12].reshape(3, 4)
        x = (xyz @ ex[:, :3].T) + ex[:, 3]
        uv = x[:, :2] / x[:, 2:] * cam[12:14] + cam[14:16]
        good = (
            (x[:, 2] > 0.1)
            & (uv[:, 0] > 0)
            & (uv[:, 0] < 1280)
            & (uv[:, 1] > 0)
            & (uv[:, 1] < 640)
        )
        box = np.percentile(uv, [0.1, 99.9], axis=0)
        rows.append(
            dict(
                frame=i,
                inside=good.mean(),
                bounds=box,
                dy=delta,
                roof_or_tire_ground_gap=HEIGHT - np.percentile(xyz[:, 1], 99.97),
            )
        )
        for j, f in targets:
            if i != f:
                continue
            e = SOLVE["events"][j]
            target = next(k for k in e["pair"] if k != "black")
            if target == "road":
                dist = abs(xyz[:, 1] - HEIGHT)
            else:
                b = actor(target, eye, t)[0]
                dist = cKDTree(b[b[:, 3] > 0.1, :3]).query(xyz)[0]
            contacts.append(
                dict(
                    event=j,
                    frame=i,
                    time=t,
                    at=e["at"],
                    other=target,
                    nearest_m=float(dist.min()),
                    under_5cm=int((dist < 0.05).sum()),
                    under_10cm=int((dist < 0.10).sum()),
                )
            )
    print(
        "Bounds",
        min(r["inside"] for r in rows),
        sum(r["inside"] > 0.99 for r in rows),
        min(x["bounds"][0, 0] for x in rows),
        max(x["bounds"][1, 0] for x in rows),
    )
    for x in contacts:
        print(x)
    log(L / "night-measures.json", dict(contacts=contacts, frames=rows))


if __name__ == "__main__":
    measure()
