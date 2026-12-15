"""Six-degree-of-freedom direct splat photography. No plate is sampled at runtime."""

from field import (
    O,
    L,
    W,
    H,
    HEIGHT,
    F,
    CX,
    CY,
    K0,
    log,
    load_ply,
    camera,
    draw,
    color,
    rigid,
    axis_quat,
)
from scans import get_car, place, LENGTH
import numpy as np
import cv2, sys
from functools import lru_cache

cv2.setNumThreads(1)
COUNT = 168
WIDTH, HH = 1440, 720
FOLDER = O / "take"
FOLDER.mkdir(parents=True, exist_ok=True)


@lru_cache(None)
def cloud(n):
    if n in LENGTH:
        return get_car(n)
    return load_ply(O / f"{n}.ply")


@lru_cache(None)
def street():
    a = cloud("street")
    idx = np.flatnonzero((abs(a[:, 1] - HEIGHT) < 0.012) & (a[:, 2] < 26))
    return a, idx, a[idx, 0], a[idx, 2]


def dress(shadows):
    a, idx, x, z = street()
    gain = np.ones_like(x)
    for rx, rz, ang, hw, hl, power in shadows:
        t = x - rx
        v = z - rz
        co, si = np.cos(ang), np.sin(ang)
        u = (co * t - si * v) / hw
        q = (si * t + co * v) / hl
        ids = np.flatnonzero((np.abs(u) < 2.4) & (np.abs(q) < 2.2))
        r = u[ids] ** 4 + q[ids] ** 4
        gain[ids] *= 1 - power * (0.66 * np.exp(-r * 0.65) + 0.27 * np.exp(-r * 0.092))
    b = a.copy()
    b[idx, 11:14] = ((a[idx, 11:14] * K0 + 0.5) * gain[:, None] - 0.5) / K0
    return b


def reflect(v, eye, strength):
    # World-space reflection on y = HEIGHT. Each reflected Gaussian is mapped
    # onto the road, with a low opacity and an elongated wet-surface footprint.
    a = v[::5]
    m = a[(a[:, 1] < HEIGHT - 0.016) & (a[:, 2] > eye[2] + 1) & (a[:, 3] > 0.13)]
    out = m.copy()
    r = (HEIGHT - eye[1]) / (2 * HEIGHT - m[:, 1] - eye[1])
    out[:, 0] = eye[0] + r * (m[:, 0] - eye[0])
    out[:, 2] = eye[2] + r * (m[:, 2] - eye[2])
    out[:, 1] = HEIGHT - 0.016
    out[:, 4:7] = np.array([0.011, 0.006, 0.052], "f")
    out[:, 7:11] = np.array([1.0, 0, 0, 0])
    out[:, 3] = m[:, 3] * strength * 0.009
    return out


def particles(age):
    rng = np.random.default_rng(426415)
    chunks = []
    for kind, count in [("iron", 390), ("glass", 240), ("mist", 360), ("dust", 190)]:
        mist = kind in ("mist", "dust")
        q = np.zeros((count, 14), "f")
        start = [1.62, 0.94, 4.65] if kind != "dust" else [-0.27, 0.97, 6.6]
        xyz = np.array(start) + rng.normal(size=(count, 3)) * (
            [0.19, 0.08, 0.24] if mist else [0.126, 0.096, 0.208]
        )
        vel = rng.normal(
            loc=[-0.52, -1.74, -0.37], scale=[2.18, 1.91, 1.88], size=(count, 3)
        )
        u = age - rng.uniform(-0.12, 0.24, count)
        if mist:
            u += 0.22
            vel *= 0.55
            vel[:, 0] -= 0.43
        if kind == "iron":
            vel *= 1.65
            vel[:, 0] -= 1.15
        if not mist:
            # Ballistics with a lossy road bounce.
            u0 = (
                -vel[:, 1]
                + np.sqrt(np.maximum(0, vel[:, 1] ** 2 + 19.62 * (HEIGHT - xyz[:, 1])))
            ) / 9.81
            xyz += vel * u[:, None]
            y = xyz[:, 1] + 4.905 * u * u
            elapsed = (u - u0).clip(0)
            y = np.where(
                u > u0,
                HEIGHT - 0.34 * (vel[:, 1] + 9.81 * u0) * elapsed + 4.905 * elapsed**2,
                y,
            )
            xyz[:, 1] = np.minimum(y, HEIGHT - 0.012)
            xyz[:, [0, 2]] -= 0.47 * vel[:, [0, 2]] * elapsed[:, None]
            vel[:, 1] += 9.81 * u
            vel[:, 1] = np.where(
                u > u0, -0.34 * (vel[:, 1] - 9.81 * elapsed) + 9.81 * elapsed, vel[:, 1]
            )
            direction = vel / np.maximum(
                1e-4, np.linalg.norm(vel, axis=1, keepdims=True)
            )
            # Quaternion aligning +X with the velocity vector.
            q[:, 7] = 1 + direction[:, 0]
            q[:, 9] = -direction[:, 2]
            q[:, 10] = direction[:, 1]
            q[:, 7:11] /= np.maximum(
                1e-5, np.linalg.norm(q[:, 7:11], axis=1, keepdims=True)
            )
            if kind == "iron":
                q[:, 3] = rng.uniform(0.5, 0.97, count) * np.clip((0.38 - u) * 5, 0, 1)
                q[:, 4] = np.linalg.norm(vel, axis=1) * rng.uniform(
                    0.001, 0.0055, count
                )
                q[:, 5:7] = rng.uniform(0.001, 0.0033, (count, 1))
                rgb = np.array([1, 0.562, 0.164]) + rng.uniform(-0.18, 0.29, (count, 1))
            else:
                q[:, 3] = rng.uniform(0.53, 0.996, count)
                q[:, 4:7] = rng.uniform(
                    [0.003, 0.001, 0.001], [0.022, 0.009, 0.005], (count, 3)
                )
                rgb = rng.uniform(0.03, 0.98, (count, 1)) * np.array([0.87, 0.956, 1])
        else:
            xyz += vel * u[:, None]
            q[:, 3] = rng.uniform(0.015, 0.066, count) * np.clip((1 - u) * 1.5, 0, 1)
            q[:, 4:7] = rng.uniform(0.04, 0.16, (count, 3)) * np.clip(
                0.24 + u[:, None] * 1.4, 0.15, 1.65
            )
            q[:, 7] = 1.0
            rgb = rng.uniform(0.50, 0.91, (count, 1)) * np.array([1, 0.929, 0.833])
        q[:, :3] = xyz
        q[:, 11:14] = (rgb.clip(0, 1) - 0.5) / K0
        chunks.append(q[(u >= 0) & (q[:, 3] > 0.003) & (q[:, 2] > 0.4)])
    return np.vstack(chunks)


def streetcam(eye, focus, zoom, roll):
    # focus in the original sensor coordinates with the desired focus depth.
    x, y, z = focus
    target = ((x - CX) * z / F, (y - CY) * z / F, z)
    return camera(WIDTH, HH, eye, target, zoom, roll, principal=(W / 2, H / 2))


def setup(frame):
    # Screen time is distinct from the short slow-motion interval after impact.
    if frame < 48:
        u = frame / 48
        eye = [-0.075 + 0.14 * u, 0.003, 0.093 * u]
        target = (833 + 21 * u, 443 + 34 * u, 8.0)
        return (
            "crossing",
            eye,
            streetcam(eye, target, 1.067 + 0.025 * u, 0.6 - 0.86 * u),
        )
    if frame < 72:
        u = (frame - 48) / 24
        eye = [0.055 - 0.09 * u, 0.013 + 0.044 * u, 0.13 + 0.16 * u]
        return (
            "grille",
            eye,
            streetcam(
                eye, (874 + 76 * u, 476 + 18 * u, 6), 1.64 + 0.32 * u, -1.6 + 2.25 * u
            ),
        )
    if frame < 101:
        u = (frame - 72) / 29
        j = np.exp(-7 * u) * np.sin(24 * u)
        eye = [0.12 - 0.132 * u, 0.012 + 0.011 * j, 0.025]
        return (
            "contact",
            eye,
            streetcam(
                eye,
                (1143 - 50 * u + 16 * j, 510 + 11 * j, 4.78),
                2.27 - 0.24 * u,
                -3 + 2.3 * j + 0.8 * u,
            ),
        )
    if frame < 146:
        u = (frame - 101) / 45
        eye = [-0.148 + 0.289 * u, -0.055 + 0.062 * u, 0.09 + 0.15 * u]
        return (
            "rise",
            eye,
            streetcam(
                eye,
                (856 + 20 * u, 425 - 4 * u, 5.4),
                1.205 - 0.043 * u,
                1.55 - 2.25 * u,
            ),
        )
    u = (frame - 146) / 22
    eye = [0.12 + 0.138 * u, -0.06 - 0.084 * u, 0.25 + 0.087 * u]
    return (
        "brace",
        eye,
        streetcam(
            eye, (964 + 104 * u, 496 + 50 * u, 5.0), 1.48 + 0.19 * u, -2.25 - 2.7 * u
        ),
    )


def pose(i, omit=None):
    label, eye, cam = setup(i)
    eye = np.array(eye, "f")
    u = i / 72
    pieces = {}
    shades = []
    paths = {}

    def add(n, v, shade, reflectance=0.4):
        if n == omit:
            return
        pieces[n] = v
        shades.extend(shade)
        if reflectance:
            pieces[n + "-bounce"] = reflect(v, eye, reflectance)
        paths[n] = {
            "mean": v[:, :3].mean(0),
            "n": len(v),
            "bounds": np.percentile(v[:, :3], [0.5, 99.5], axis=0),
        }

    # Red coupe exits along the waterfront in the opposite direction.
    k = min(u, 1) + max(u - 1, 0) * 0.1
    dx = -2.08 * k + 0.195
    dz = 4.95 * k - 0.34
    v = rigid(cloud("lead"), [dx, 0, dz])
    add("lead", v, [(-5.61 + dx, 10.54 + dz, -0.46, 1.15, 1.99, 0.84)])

    def real(n, x, z, yaw, gain=1):
        a = cloud(n)
        origin = np.array([x, HEIGHT - 0.016, z], "f")
        v = place(a, eye, origin, yaw)
        v[:, 11:14] = (
            (v[:, 11:14] * K0 + 0.5) * np.array([1.05, 0.983, 0.93]) * gain - 0.5
        ) / K0
        add(n, v, [(x, z, yaw, 1.08, LENGTH[n] * 0.55, 0.96)], 0.47)

    # Separate multiview scans, transformed in their own local basis.
    t = min(u, 1) + max(0, u - 1) * 0.115
    real("chevy", -2.95 + 1.83 * t, 18.25 - 5.5 * t, -0.34, 0.80)
    real("dodge-durango", -5.92 + 2.67 * t, 18.50 - 6.70 * t, -0.435, 0.82)
    if i < 72:
        # A near lane drives left across the view of the approaching black car.
        real(
            "toyota-camry",
            0.52 + 3.85 * t - 1.53 * t * t,
            11.23 - 4.75 * t,
            -0.48 + 0.28 * t + 0.52 * t**5,
            0.92,
        )
        dz = 9.37 * (1 - u) - 0.392
        dx = -dz * 0.39
        v = rigid(cloud("intact"), [dx, 0.002 * np.sin(i * 0.92), dz])
        add(
            "intact",
            v,
            [
                (dx + 0.16, dz + 6.56, -0.30, 1.27, 2.06, 0.98),
                (dx - 0.39, dz + 5.4, -0.35, 0.43, 0.8, 0.99),
            ],
            0.88,
        )
    else:
        tv = (i - 72) / 96
        # Pose change on the complete impact group. It is not an interpolated
        # in-between car and does not change the crushed panel geometry.
        a = np.radians(-2.85 + 4.85 * tv)
        offset = [0.031 * tv, -0.025 * tv, -0.132 * tv]
        v = rigid(
            cloud("wreck"),
            offset,
            axis_quat(0, 0, 1, a),
            np.array([1.8, 1.12, 4.66], "f"),
        )
        add(
            "wreck",
            v,
            [
                (0.88, 5.53, -0.21, 1.48, 1.89, 0.84),
                (2.40, 4.92, 0.27, 1.4, 1.68, 1),
                (1.77, 4.51, 0.16, 0.88, 0.66, 0.95),
            ],
            0.6,
        )
        pieces["fragments"] = particles(0.054 + 0.54 * tv)
    pieces["street"] = dress(shades)
    return label, cam, pieces, paths


def frame(i, omit=None, pack=False):
    name, cam, items, paths = pose(i, omit)
    v = np.vstack(list(items.values()))
    if pack:
        from field import write_ply

        write_ply(O / f"assembled-{i:03d}.ply", v)
        log(
            L / f"assembled-{i:03d}.json",
            dict(
                frame=i,
                camera=cam,
                count=len(v),
                groups={k: len(g) for k, g in items.items()},
            ),
        )
    out = draw(v, WIDTH, HH, cam)
    alpha = out[:, :, 3]
    im = color(out)
    stat = dict(
        frame=i,
        shot=name,
        count=len(v),
        eye_matrix_and_intrinsics=cam,
        actors=paths,
        missing=int(np.sum(alpha < 0.01)),
        thin_fraction=float((alpha < 0.8).mean()),
        depth_median=float(np.median(out[:, :, 4])),
    )
    return im, stat, out[:, :, 4]


def previews(values):
    for i in values:
        im, stat, _ = frame(i)
        cv2.imwrite(str(O / f"proof-{i}.jpg"), np.uint8(im[:, :, ::-1] * 255), [1, 95])
        print(i, stat["missing"], stat["thin_fraction"], flush=True)


if __name__ == "__main__":
    previews(list(map(int, sys.argv[1:])))
