"""Fit visual translation offsets to the recorded contacts without changing the simulation."""

from arcade import TIMES, DATA, SOLVE, lens, actor, HEIGHT
from field import L, log
from scipy.spatial import cKDTree
from scipy.interpolate import PchipInterpolator
import numpy as np


def align():
    targets = []
    for j, e in enumerate(SOLVE["events"]):
        if (
            e["at"] > TIMES[-1]
            or "black" not in e["pair"]
            or not all(k in DATA or k == "road" for k in e["pair"])
        ):
            continue
        a, b = [int(np.argmin(abs(TIMES - e[key]))) for key in ("at", "last")]
        target = next(k for k in e["pair"] if k != "black")
        targets.append((target, j, a, b))
    series = {
        "black": {
            0: [0.0, 0.0, 0.0],
            104: [0.0, 0.0, 0.0],
            148: [0.0, 0.0, 0.0],
            191: [0.0, 0.0, 0.0],
        },
        "silver": {
            0: [0.0, 0.0, 0.0],
            43: [0.0, 0.0, 0.0],
            76: [0.0, 0.0, 0.0],
            191: [0.0, 0.0, 0.0],
        },
        "amber": {
            0: [0.0, 0.0, 0.0],
            39: [0.0, 0.0, 0.0],
            83: [0.0, 0.0, 0.0],
            191: [0.0, 0.0, 0.0],
        },
    }
    # Match asphalt in short windows around the first two road contacts.
    for k, j, f, end in targets:
        if k != "road" or f >= 174:
            continue
        for i in range(f - 1, end + 2):
            x = actor("black", lens(i)[0], TIMES[i], correct=False)[0]
            gap = HEIGHT - float(np.percentile(x[x[:, 3] > 0.1, 1], 99.97))
            series["black"][i] = [0.0, gap, 0.0]

    def fit(k):
        points = sorted(series[k])
        return PchipInterpolator(points, [series[k][i] for i in points])(
            np.arange(len(TIMES))
        )

    lifts = fit("black")
    details = []
    for k, j, f, end in targets:
        if k == "road":
            continue
        for i in sorted(set([*range(f, end + 1, 3), end])):

            def cloud(name):
                b = actor(name, lens(i)[0], TIMES[i], correct=False)[0]
                return b[b[:, 3] > 0.16, :3].astype(float)

            a = cloud("black") + lifts[i]
            b = cloud(k)
            # Weighted vertical distance picks surface samples at the same height.
            scale = [1.0, 6.0, 1.0]
            tree = cKDTree(a * scale)
            center = np.mean(a, axis=0)
            axis = np.mean(b, axis=0) - center
            axis[1] = 0
            axis /= np.linalg.norm(axis)
            group = b[(b - center) @ axis < np.max((a - center) @ axis) + 1.28]
            d, idx = tree.query(group * scale, distance_upper_bound=1.2)
            best = np.argmin(d)
            assert np.isfinite(d[best])
            shift = a[idx[best]] - group[best]
            shift[1] = 0
            norm = np.linalg.norm(shift)
            shift *= max(0.0, 1.0 - 0.013 / max(norm, 0.001))
            series[k][i] = shift.tolist()
            details.append(
                dict(frame=i, other=k, displacement=shift, norm_m=np.linalg.norm(shift))
            )
            print(i, k, shift.round(3), flush=True)
    log(
        L / "alignment.json", dict(delta={k: fit(k) for k in DATA}, constraints=details)
    )


if __name__ == "__main__":
    align()
