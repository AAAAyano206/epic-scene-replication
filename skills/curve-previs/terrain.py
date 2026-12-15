"""Original layered coastal landscape. Static triangles are shared by every convoy."""

import itertools
import math
from random import Random

from layout import LANE, route, yaw


def terrain():
    rng = Random(174)
    vertices = []
    faces = []
    slots = []
    keys = {}

    def poly(pts, hexcode, tag=0):
        idx = keys.setdefault((hexcode, tag), len(keys))
        slots.append(idx)
        faces.append(tuple(range(len(vertices), len(vertices) + len(pts))))
        vertices.extend(pts)

    def strip(a, b, d1, d2, z1, z2, color, tag=0, step=1.25):
        k = max(1, math.ceil((b - a) / step))
        for i in range(k):
            u = a + (b - a) * i / k
            v = a + (b - a) * (i + 1) / k
            poly(
                [
                    route(u, d1, z1),
                    route(u, d2, z2),
                    route(v, d2, z2),
                    route(v, d1, z1),
                ],
                color,
                tag,
            )

    def pole(s, d, z, w, h, color):
        strip(s - w / 2, s + w / 2, d - w / 2, d - w / 2, z, z + h, color)
        strip(s - w / 2, s + w / 2, d + w / 2, d + w / 2, z + h, z, color)
        for u in (s - w / 2, s + w / 2):
            poly(
                [
                    route(u, d - w / 2, z),
                    route(u, d + w / 2, z),
                    route(u, d + w / 2, z + h),
                    route(u, d - w / 2, z + h),
                ],
                color,
            )

    def canopy(center, r, ht, col):
        cx, cy, cz = center
        phase = rng.random() * 6
        pts = [
            (
                cx + math.cos(phase + i * math.pi / 3) * r,
                cy + math.sin(phase + i * math.pi / 3) * r,
                cz + rng.uniform(-0.15, 0.15) * ht,
            )
            for i in range(6)
        ]
        for a, b in zip(pts, pts[1:] + pts[:1]):
            poly([a, b, (cx, cy, cz + ht)], col, 4)
            poly([b, a, (cx, cy, cz - 0.5 * ht)], col, 4)

    lo, hi = -295, 210
    strip(lo, hi, -6.7, 6.7, 0, 0, "454b50", 1, 0.7)
    for side in (-1, 1):
        strip(lo, hi, side * 6.67, side * 7.7, -0.014, -0.05, "898579", 3)
        strip(lo, hi, side * 5.58, side * 5.73, 0.015, 0.015, "f1eee3", 2)
        for u in range(lo, hi, 9):
            strip(
                u,
                u + 3.6,
                side * LANE / 2 - 0.073,
                side * LANE / 2 + 0.073,
                0.02,
                0.02,
                "f7f7ee",
                2,
            )
        for h, offset in [(0.25, 0), (0.57, 0.045)]:
            strip(
                lo,
                hi,
                side * (6.71 + offset),
                side * (6.71 + offset),
                h,
                h + 0.21,
                "acb6bb",
                5,
            )
            strip(
                lo,
                hi,
                side * (6.71 + offset),
                side * (6.84 + offset),
                h + 0.21,
                h + 0.23,
                "dae2e1",
                5,
            )
        for i in range(lo, hi, 3):
            pole(i, side * 6.92, -0.1, 0.15, 1.02, "677783")
            if i % 6 == 1:
                pole(i, side * 6.57, 0.53, 0.115, 0.18, "f0af3b")
    # Sea and distant headland, behind the outside rail.
    poly(
        [(-600, -600, -8), (620, -600, -8), (620, 600, -8), (-600, 600, -8)],
        "317d8c",
        6,
    )
    for z, offset, col in [(14, 230, "536f79"), (24, 325, "739099")]:
        ridge = [
            (
                x,
                -offset + 8 * math.sin(x / 82),
                z
                * (
                    0.85
                    + 0.5 * math.sin(x / 41 + offset)
                    + 0.2 * math.sin(x / 14)
                    + rng.random() * 0.1
                ),
            )
            for x in range(-600, 600, 7)
        ]
        for a, b in itertools.pairwise(ridge):
            poly([(a[0], a[1], -10), (b[0], b[1], -10), b, a], col, 3)
    # Rock face on screen right. Build stratified irregular triangles with real height.
    rings = []
    for s in range(lo - 4, hi + 6, 2):
        wave = math.sin(s / 10) * 0.9 + math.sin(s / 21) * 1.3
        row = []
        for k, (d, z) in enumerate(
            [
                (7.1, -0.19),
                (8.1, 0.65),
                (9.5, 3.8),
                (11, 6.3),
                (14, 10),
                (19, 13),
                (26, 15),
                (40, 12),
                (66, 9),
            ]
        ):
            r = min(k / 4, 1.0)
            pt = route(
                s + rng.uniform(-0.65, 0.65),
                -d - rng.uniform(-0.9, 0.9) * r - wave * r,
                z + (wave * 1.8 + rng.uniform(-1.35, 1.35)) * r,
            )
            row.append(pt)
            if k in (2, 4, 5, 6, 7) and rng.random() < 0.46:
                canopy(
                    pt,
                    rng.uniform(0.5, 1.32 if k == 2 else 2.3),
                    rng.uniform(0.5, 2),
                    rng.choice(["4a6032", "556330", "556e48", "686f3c", "344c2f"]),
                )
            if k in (4, 5, 6) and rng.random() < 0.29:
                size = rng.uniform(2.2, 4.6)
                for q in (0, 0.23, 0.45):
                    canopy(
                        (pt[0], pt[1], pt[2] + size * (q + 0.2)),
                        size * (0.36 - 0.29 * q),
                        size * 0.73,
                        "304631",
                    )
        rings.append(row)
    for a, b in itertools.pairwise(rings):
        for k in range(len(a) - 1):
            colors = (
                ["998b73", "ad9c7f", "b19f87", "827c70", "958977", "baa78c"]
                if k < 5
                else ["627043", "727845", "807548"]
            )
            poly([a[k], b[k], a[k + 1]], rng.choice(colors), 3)
            poly([a[k + 1], b[k], b[k + 1]], rng.choice(colors), 3)
    # Chevron boards face the camera on successive outside bends.
    for s in range(-197, 158, 12):
        bend = yaw(s + 5) - yaw(s - 5)
        if abs(bend) < 0.043:
            continue
        side = 1 if bend > 0 else -1
        d = side * 7.28
        pole(s, d, -0.1, 0.10, 1.96, "808b90")

        def sign(points, offset, col, s=s, d=d):
            poly([route(s + offset, d + x, z + 1.84) for x, z in points], col)

        sign([(-0.5, -0.53), (0.5, -0.53), (0.5, 0.53), (-0.5, 0.53)], 0, "22262b")
        sign(
            [(-0.46, -0.49), (0.46, -0.49), (0.46, 0.49), (-0.46, 0.49)],
            0.015,
            "ffbd31",
        )
        sign(
            [
                (side * x, z)
                for x, z in [
                    (0.29, 0.48),
                    (-0.03, 0.48),
                    (-0.36, 0),
                    (-0.03, -0.48),
                    (0.29, -0.48),
                    (-0.03, 0),
                ]
            ],
            0.03,
            "191b18",
        )
    return vertices, faces, slots, list(keys)
