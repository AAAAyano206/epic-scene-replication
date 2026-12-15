"""Cut list, physical time, point of view and driving up to dynamics handoff."""

from pathlib import Path
import json, math
from math import sin, cos
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "research/2026-12-14-harbor-impact"
LOG = BASE / "logs"
OUT = BASE / "outputs"
TMP = ROOT / ".runtime/impact"
SIM = json.loads((LOG / "simulation.json").read_text())
CARS = list(SIM["starts"])
SAMPLES = {car: np.asarray([r[car] for r in SIM["stream"]]) for car in CARS}
# Each camera gets its own animated object so a shutter never crosses a cut.
CUTS = [
    (0, -4.35, "avenue"),
    (30, -3.10, "lead"),
    (55, -2.06, "hunt"),
    (77, -1.15, "gap"),
    (105, -0.25, "choice"),
    (128, 0.30, "crush"),
    (157, 0.605, "closing"),
    (180, 1.065, "shunt"),
    (207, 1.55, "pivot"),
    (229, 2.12, "roof"),
    (259, 2.87, "bounce"),
    (290, 3.98, "slide"),
    (317, 5.01, "blockade"),
    (351, 6.22, "escape"),
    (384, 7.595, "out"),
]
COUNT = CUTS[-1][0]
TIMES = np.interp(np.arange(COUNT), [c[0] for c in CUTS], [c[1] for c in CUTS])


def screen(t):
    return float(np.interp(t, TIMES, np.arange(COUNT))) / 24


def smooth(v):
    u = max(0, min(1, v))
    return u * u * (3 - 2 * u)


def drive(car, t):
    if car == "red":

        def path(t):
            if t <= 0:
                y = 8.5 + 32 * t + 1.94 * t * t
            else:
                b = min(t, 4.1)
                y = (
                    8.5
                    + 32 * b
                    - 2.6 * b * b
                    + 10.68 * max(0, t - b)
                    + 1.8 * max(0, t - 5.0) ** 2
                )
            x = 5.35 - 3.92 * smooth((t + 1.48) / 1.45) + 0.37 * smooth((t - 1.4) / 2.1)
            return x, y
    else:
        x0, y0, v, r = SIM["starts"][car]

        def path(t):
            if car == "black":
                y = v * cos(r) * t + 1.92 * t * t
                x = (
                    x0
                    - sin(r) * v * t * math.exp(1.7 * t)
                    - 2.24 * smooth((-t - 0.3) / 1.85)
                )
            elif car == "amber":
                y = y0 + v * t + 0.89 * t * t
                x = x0 + 1.75 * smooth(-t / 1.8)
            else:
                y = y0 + v * t * cos(r)
                x = x0 - sin(r) * v * t * math.exp(0.8 * t)
            return x, y

    x, y = path(t)
    x1, y1 = path(t - 0.0001)
    yaw = math.atan2(x1 - x, y - y1)
    return np.array(
        [
            x,
            y,
            0.0015,
            cos(yaw / 2),
            0,
            0,
            sin(yaw / 2),
            (x - x1) * 10000,
            (y - y1) * 10000,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
        ]
    )


def sample(car, t):
    if car == "red" or t < 0:
        return drive(car, t)
    a = SAMPLES[car]
    p = min(len(a) - 1.00001, t * SIM["samples"])
    i = int(p)
    v = a[i] * (1 - (p - i)) + a[i + 1] * (p - i)
    v[3:7] /= np.linalg.norm(v[3:7])
    return v


def shots():
    for (start, from_s, name), (end, to_s, _) in zip(CUTS, CUTS[1:]):
        yield name, start, end, from_s, to_s


def camera(name, t, u):
    r, b, s, c, a = [sample(k, t) for k in ("red", "black", "silver", "bus", "amber")]
    x, y = b[:2]
    # eye, direction point, focal length, roll (degrees), aperture
    if name == "avenue":
        return (
            (-8.3 + 2.4 * u, y + 42 - u * 4, 14.6 - u * 4.8),
            (3.9, y + 10.85, 0.75),
            30,
            0,
            6,
        )
    if name == "lead":
        return (
            (r[0] + 3.95 - 1.1 * u, r[1] + 6.85 - u * 0.88, 0.64),
            (r[0] - 0.95, r[1] - 0.72, 0.82),
            37,
            -2.4,
            3.6,
        )
    if name == "hunt":
        return (
            (x - 5.2, y + 5.6 - u * 3.4, 0.48 + u * 0.34),
            (x, y + 0.63, 0.88),
            33,
            2.8,
            4.0,
        )
    if name == "gap":
        return (
            (8.3 - 1.8 * u, y - 10.4, 2.05 + 2.3 * u),
            (3.25, y + 3.1, 0.98),
            33,
            -1.4,
            5.6,
        )
    if name == "choice":
        return (
            (-2.4 + 2.2 * u, y - 15.9, 10.8 - 2.3 * u),
            (4.0, y + 5.0, 0.75),
            28,
            0,
            6.3,
        )
    if name == "crush":
        return (
            (-4.4 + u * 0.35, 12.5 + u * 4.2, 1.36 + u * 0.8),
            (4.55, 16.8 + u * 2.45, 0.87),
            35,
            -2.0,
            4.8,
        )
    if name == "closing":
        return (7.7, -8.45 + u * 6.6, 11.3), (4.7, 9.6 + 5 * u, 1), 28, 0.0, 6.3
    if name == "shunt":
        return (
            (-4.1, 13.8 + u * 3.9, 0.56 + u * 0.65),
            (3.23, y - 1.73, 1.02),
            32,
            1.4,
            4.2,
        )
    if name == "pivot":
        return (-5.9 + u, 27.4 + u * 3.1, 1.35), (4.05, y + 0.87, 1.15), 34, 0, 4.2
    if name == "roof":
        return (
            (-6.5 + 1.13 * u, y - 4.9 + 4.2 * u, 0.82 + 0.37 * u),
            (x + 0.77, y + 0.22, 1.39),
            34,
            -2.3 + u * 4.15,
            4.8,
        )
    if name == "bounce":
        return (
            (-3.58 + u * 2.8, y + 11.3 - 1.05 * u, 1.14 + 1.36 * u),
            (x + 1.25, y, 1.19),
            37,
            1,
            5.0,
        )
    if name == "slide":
        return (
            (-4.68 - u * 0.62, y - 7.8 + u * 3.6, 0.54 + 0.23 * u),
            (x + 0.35, y, 1.28),
            33,
            1.25,
            4.5,
        )
    if name == "blockade":
        return (-7.1, 7.0 - u * 24, 20 + u * 18), (2.5, 31.0 - u * 8, 0.30), 24, 0, 8
    if name == "escape":
        return (
            (7.75 - u * 1.9, r[1] + 8.0 - u * 3.9, 1.08 - u * 0.48),
            (r[0], r[1] + 0.52, 0.88),
            42,
            0,
            4.8,
        )
    raise KeyError(name)


def soundtrack():
    events = []

    def add(s, kind, pan, gain):
        events.append({"time": round(s, 4), "kind": kind, "pan": pan, "gain": gain})

    for s, k, p, g in [
        (0.18, "engine", 0.24, 0.83),
        (1.19, "pass", -0.4, 0.7),
        (2.28, "engine", -0.4, 1.0),
        (3.88, "brake", 0.36, 0.92),
        (4.42, "pass", -0.42, 0.87),
        (7.10, "brake", 0.15, 0.64),
        (14.62, "engine", 0.15, 0.77),
        (15.58, "end", 0, 0.81),
    ]:
        add(s, k, p, g)
    for i, e in enumerate(SIM["events"]):
        if e["impulse"] < 1700:
            continue
        s = screen(e["at"])
        pan = -0.24 if i in (0, 2) else 0.26
        strength = min(1.2, 0.4 + math.sqrt(e["impulse"] / 50000) * 0.75)
        if "road" in e["pair"]:
            add(s, "scrape", pan, strength)
            add(s, "roll", pan, 0.72)
        else:
            add(s, "hit", pan, strength)
            add(s + 0.047, "glass", pan, strength * 0.79)
    return dict(
        duration=COUNT / 24, seed=261214, events=sorted(events, key=lambda e: e["time"])
    )


if __name__ == "__main__":
    (LOG / "timeline.json").write_text(json.dumps(soundtrack(), indent=2))
    (LOG / "shots.json").write_text(
        json.dumps(
            [
                dict(shot=k, start=a, end_exclusive=b, sim_start=t1, sim_end=t2)
                for k, a, b, t1, t2 in shots()
            ],
            indent=2,
        )
    )
    for k, a, b, t1, t2 in shots():
        print(
            k,
            a,
            round(t1, 3),
            [
                (n, *(round(float(f), 1) for f in sample(n, t1)[:2]))
                for n in ["red"] + CARS
            ],
        )
