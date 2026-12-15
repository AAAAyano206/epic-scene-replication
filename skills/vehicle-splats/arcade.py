"""A second, side-on street. Map the cached rigid poses and measured slider
strokes to full SH3 scans. This is a visual retarget, not a new crash solve."""

from field import L, O, B, K0, read, log, sha, load_ply, draw, rigid, color
from scans import bake, LENGTH, get_car
from studio import writer, finish
from scipy.spatial.transform import Rotation
from functools import lru_cache
import sys, time, cv2
import numpy as np

SOURCE = B.parent / "2026-12-14-harbor-cascade/logs/pileup.json"
SOLVE = read(SOURCE)
W, H = 1280, 640
HEIGHT = 2.36
ORIGIN = np.array([-24.0, HEIGHT, 17.95])
BASIS = np.array([[0.0, 1.0, 0.0], [0.0, 0.0, -1.0], [-1.0, 0.0, 0.0]])
LOCAL = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]])
DATA = {
    "black": ("dodge-durango", 4.9, 1.0),
    "silver": ("toyota-camry", 4.65, 0.86),
    "amber": ("chevy", 4.70, 0.93),
}
PATH = O / "arcade-aligned"
PATH.mkdir(exist_ok=True)
TIMES = np.interp(
    np.arange(192),
    [0, 19, 39, 62, 76, 100, 114, 143, 158, 174, 191],
    [0.143, 0.39375, 0.737, 1.1646, 1.405, 1.944, 2.46, 3.27, 3.84, 4.63, 5.32],
)


def to_view(x):
    return np.asarray(x) @ BASIS.T + ORIGIN


def state(name, t):
    idx = t * 96
    i = int(idx)
    a, b = [np.array(SOLVE["stream"][k][name]) for k in [i, i + 1]]
    if a[3:7] @ b[3:7] < 0:
        b[3:7] *= -1
    v = a + (b - a) * (idx - i)
    v[3:7] /= np.linalg.norm(v[3:7])
    return v


@lru_cache(None)
def car(k):
    name, length, _ = DATA[k]
    a = get_car(name)
    ratio = length / LENGTH[name]
    a[:, :3] *= ratio
    a[:, 4:7] *= ratio
    a = a[(a[:, 1] > -0.012) & (a[:, 3] > 0.007)].copy()
    return a


def squeeze(a, front, back, half):
    # Piecewise bending, compression and outward buckling in the body frame.
    # Push the covariance through the local deformation Jacobian too.
    for sign, stroke in ((-1.0, front), (1.0, back)):
        if stroke < 0.008:
            continue
        band = 1.18
        ids = np.flatnonzero(sign * a[:, 2] > half - band)
        p = a[ids]
        x, y, z = p[:, :3].T.copy()
        q = ((sign * z - half + band) / band).clip(0, 1)
        r = np.minimum(1, np.maximum(0, (y - 0.23) / 0.4))
        c = 0.98 * min(0.52, stroke)
        b = 0.89 + sign * 0.13 * x
        phase = 7.4 * q + 0.35 * x
        p[:, 2] = z - sign * c * b * q * q
        p[:, 1] = y + c * 0.45 * r * q * np.sin(phase)
        p[:, 0] = x * (1 + 0.105 * c * q)
        J = np.tile(np.eye(3, dtype="f"), (len(p), 1, 1))
        J[:, 0, 0] += 0.105 * c * q
        J[:, 0, 2] = 0.105 * c * x * sign / band
        J[:, 1, 2] = (
            0.45 * c * r * (np.sin(phase) + 7.4 * q * np.cos(phase)) * sign / band
        )
        J[:, 1, 0] = 0.45 * c * r * q * np.cos(phase) * 0.35
        J[:, 1, 1] += 0.45 * c * ((r > 0) & (r < 1)) * q * np.sin(phase) / 0.4
        J[:, 2, 2] = np.maximum(0.15, 1.0 - 2 * c * b * q / band)
        J[:, 2, 0] = -0.13 * c * q * q
        A = J @ (
            Rotation.from_quat(p[:, 7:11], scalar_first=True).as_matrix()
            * p[:, None, 4:7]
        )
        val, U = np.linalg.eigh(A @ A.transpose(0, 2, 1))
        U[:, :, 0] *= np.where(np.linalg.det(U) < 0, -1.0, 1.0)[:, None]
        p[:, 4:7] = np.sqrt(np.maximum(val, 1.0e-12))
        p[:, 7:11] = Rotation.from_matrix(U).as_quat(scalar_first=True)
        a[ids] = p
    return a


WHEELS = {
    "black": (-1.635, 1.338, 0.371, 0.88),
    "silver": (-1.397, 1.244, 0.303, 0.795),
    "amber": (-1.562, 1.328, 0.344, 0.768),
}


@lru_cache(None)
def undertray():
    # The phone never saw the underside. Author a separate, dark serviceable
    # floor, cross members, twin exhaust runs and mufflers in local 3D.
    r = np.random.default_rng(60251)
    rows = []

    def sheet(x, y, z, sx, sy, sz, c):
        X, Y, Z = np.broadcast_arrays(x, y, z)
        q = np.zeros((X.size, 14), "f")
        q[:, :3] = np.c_[X.flatten(), Y.flatten(), Z.flatten()]
        q[:, 4:7] = [sx, sy, sz]
        q[:, 7] = 1
        q[:, 3] = 0.953
        v = np.asarray(c) + r.normal(0, 0.012, (len(q), 1))
        q[:, 11:14] = (v.clip(0.009, 0.9) - 0.5) / K0
        rows.append(q)

    x, z = np.mgrid[-0.76:0.761:0.022, -2.12:2.08:0.021]
    sheet(
        x, 0.214 + 0.016 * np.cos(30 * x), z, 0.016, 0.014, 0.016, [0.057, 0.06, 0.066]
    )
    for sign in [-1, 1]:
        q = np.arange(-1.98, 1.94, 0.016)
        sheet(sign * 0.575, 0.161, q, 0.054, 0.041, 0.018, [0.095, 0.10, 0.114])
        sheet(sign * 0.54, 0.126, q, 0.009, 0.009, 0.017, [0.2, 0.208, 0.216])
        pipe = sign * (
            0.223 + 0.127 * np.tanh(3 * q) + 0.167 * np.tanh(12 * (q - 1.21))
        )
        sheet(pipe, 0.135, q, 0.034, 0.032, 0.014, [0.254, 0.245, 0.21])
        sheet(pipe + sign * 0.019, 0.109, q, 0.012, 0.007, 0.014, [0.37, 0.363, 0.352])
        q = np.arange(1.47, 1.99, 0.013)
        sheet(0.495 * sign, 0.145, q, 0.106, 0.047, 0.016, [0.226, 0.226, 0.228])
        for edge in [1.47, 1.97]:
            sheet(
                np.arange(-0.104, 0.11, 0.012) + 0.495 * sign,
                0.10,
                edge,
                0.01,
                0.019,
                0.009,
                [0.34, 0.32, 0.295],
            )
    for z0 in [-1.57, -1.1, 0.48, 1.32]:
        q = np.arange(-0.741, 0.745, 0.016)
        sheet(q, 0.15, z0, 0.014, 0.032, 0.05, [0.115, 0.127, 0.128])
        sheet(q, 0.124, z0 + 0.037, 0.014, 0.013, 0.013, [0.18, 0.185, 0.194])
    for z0 in [-1.63, 1.34]:
        sheet(
            np.arange(-0.85, 0.86, 0.017),
            0.213,
            z0,
            0.016,
            0.057,
            0.057,
            [0.07, 0.079, 0.08],
        )
        sheet(0.0, 0.181, z0, 0.122, 0.087, 0.132, [0.13, 0.135, 0.14])
    for a, b in ((-0.69, -0.48), (-0.44, -0.15), (0.14, 0.44), (0.47, 0.69)):
        x, z = np.mgrid[a:b:0.017, -0.89:0.36:0.015]
        sheet(
            x,
            0.178 + 0.01 * np.cos(57 * x),
            z,
            0.014,
            0.008,
            0.014,
            [0.09, 0.095, 0.096],
        )
    return np.vstack(rows)


@lru_cache(None)
def wheel_travel(k):
    a = np.array([x[k][:7] for x in SOLVE["stream"]])
    dirs = Rotation.from_quat(a[:, 3:7], scalar_first=True).apply([0.0, 1.0, 0.0])
    d = (np.diff(a[:, :3], axis=0) * dirs[:-1]).sum(1)
    return np.cumsum(np.r_[0, d])


def animate(k, t, a):
    front, back, r, offset = WHEELS[k]
    d = wheel_travel(k)
    phi = -np.interp(t * 96, np.arange(len(d)), d) / r
    for z0 in (front, back):
        for side in (-1, 1):
            center = np.array([side * offset, r, z0], "f")
            diff = a[:, :3] - center
            ix = np.flatnonzero(
                (abs(diff[:, 0]) < 0.182)
                & (diff[:, 1] ** 2 + diff[:, 2] ** 2 < (0.88 * r) ** 2)
            )
            a[ix] = rigid(
                a[ix],
                np.zeros(3),
                np.array([np.cos(phi / 2), np.sin(phi / 2), 0, 0], "f"),
                center,
            )
    if k == "black":
        x, y, z = a[:, :3].T
        a = np.vstack(
            [a[~((abs(x) < 0.693) & (y < 0.26) & (abs(z) < 2.13))], undertray()]
        )
    return a


@lru_cache(None)
def corrections():
    return {k: np.asarray(v) for k, v in read(L / "alignment.json")["delta"].items()}


def actor(k, eye, t, correct=True):
    v = state(k, t)
    R = BASIS @ Rotation.from_quat(v[3:7], scalar_first=True).as_matrix() @ LOCAL
    root = to_view(v[:3])
    a = bake(car(k), R.T @ (eye - root))
    a = animate(k, t, a)
    x, y, z = a[:, :3].T
    rgb = a[:, 11:] * K0 + 0.5
    rear = (
        (z > DATA[k][1] * 0.40)
        & (y > 0.55)
        & (y < 1.26)
        & (rgb[:, 0] > 1.55 * rgb[:, 2])
        & (rgb[:, 0] > 0.21)
    )
    rgb[rear] = np.clip(rgb[rear] * [2.04, 1.03, 0.85] + [0.17, 0.01, 0.00], 0.0, 1.0)
    a[:, 11:] = (rgb - 0.5) / K0
    a = squeeze(a, v[13], v[14], DATA[k][1] * 0.5)
    b = rigid(
        a,
        root,
        Rotation.from_matrix(R).as_quat(scalar_first=True).astype("f"),
        np.zeros(3, "f"),
    )
    # Match the scanned roof line to the road after the proxy shell hits.
    delta = 0.0
    if k == "black" and t > 4.59:
        delta = (HEIGHT - np.percentile(b[:, 1], 99.97)) * min(1.0, (t - 4.59) / 0.104)
        b[:, 1] += delta
        root[1] += delta
    if correct:
        curve = corrections()[k]
        d = np.array([np.interp(t, TIMES, c) for c in curve.T])
        b[:, :3] += d
        root += d
        delta += d[1]
    # The light metering changes under the steel spans. Keep view-dependent SH.
    c = b[:, 11:] * K0 + 0.5
    x, y, z = b[:, :3].T
    pool = np.maximum(0, np.cos((x + 0.65 * z) * 0.813)) ** 6
    col = c * np.array([0.67, 0.788, 0.916]) * DATA[k][2] + np.array(
        [0.3, 0.148, 0.041]
    ) * pool[:, None] * np.sqrt(c.clip(0, 1))
    b[:, 11:] = (col.clip(0, 1) - 0.5) / K0
    return b, root, R, v, delta


@lru_cache(None)
def world():
    # Extend the ground beyond the acquisition frustum in metric coordinates.
    # The outer facade returns continue the industrial bay at both street ends.
    # Each new sample is a 3D Gaussian, shared by every frame.
    plate = load_ply(O / "viaduct.ply").reshape(941, 1672, 14)
    blocks = []

    def reflect(col):
        m = col % 3344
        return np.where(m < 1672, m, 3343 - m)

    # Constrain inverse-depth jitter to a shallow relief on the facade.
    rows = np.arange(35, 584)
    x = np.arange(-590, 2470)
    facade = plate[
        rows[:, None], np.where(x < 0, x + 1131, np.where(x >= 1672, x - 1131, x))
    ]
    z = 28.12 + 0.007 * np.minimum(19, facade[:, :, 2] - 25.5)
    facade[:, :, 0] = (x[None, :] + 0.5 - 836) * z / 885
    facade[:, :, 1] = (rows[:, None] + 0.5 - 510) * z / 885
    facade[:, :, 2] = z
    facade[:, :, 4:7] = [0.023, 0.024, 0.010]
    facade[:, :, 7:11] = [1, 0, 0, 0]
    blocks.append(facade.reshape(-1, 14))
    for i in range(584, 1220):
        z = 885 * HEIGHT / (i + 0.5 - 510)
        spacing = max(0.016, z / 885)
        # Equal world spacing across street at each depth, including outside original field.
        x = np.arange(-47, 49, spacing)
        cols = reflect(np.floor(x * 885 / z + 836).astype(int))
        q = plate[min(i, 1881 - i), cols]
        q[:, 0] = x
        q[:, 1] = HEIGHT
        q[:, 2] = z
        q[:, 4:7] = [0.73 * spacing, 0.0025, 0.756 * z / (i - 510)]
        q[:, 7:11] = [1, 0, 0, 0]
        blocks.append(q)
    base = np.vstack(blocks)
    return base


def ground(cars, cam):
    full = world()
    rot = cam[:12].reshape(3, 4)
    x, y, z = full[:, :3].T
    depth = x * rot[2, 0] + y * rot[2, 1] + z * rot[2, 2] + rot[2, 3]
    u = x * rot[0, 0] + y * rot[0, 1] + z * rot[0, 2] + rot[0, 3]
    v = x * rot[1, 0] + y * rot[1, 1] + z * rot[1, 2] + rot[1, 3]
    out = full[
        (abs(u) < depth * ((W * 0.5 + 29) / cam[12]))
        & (abs(v) < depth * ((H * 0.5 + 32) / cam[13]))
    ]
    idx = np.flatnonzero(np.abs(out[:, 1] - HEIGHT) < 0.003)
    x, z = out[idx, 0], out[idx, 2]
    shade = np.ones(len(idx), "f")
    for k, (a, root, R, v, delta) in cars.items():
        l = DATA[k][1]
        center = np.mean(a[:, :3], axis=0)
        xx = x - center[0]
        zz = z - center[2]
        ids = np.flatnonzero((abs(xx) < 4.7) & (abs(zz) < 4.7))
        # Project the entire oriented body, including height. A 2-axis
        # footprint would diverge when the car stands on its side.
        M = R[[0, 2], :] @ np.diag([1.04, 0.81, l * 0.485])
        inv = np.linalg.inv(M @ M.T + 0.013 * np.eye(2))
        r = (
            inv[0, 0] * xx[ids] ** 2
            + 2 * inv[0, 1] * zz[ids] * xx[ids]
            + inv[1, 1] * zz[ids] ** 2
        )
        gap = max(0, HEIGHT - np.percentile(a[:, 1], 99.9))
        shade[ids] *= 1.0 - (0.65 * np.exp(-r * r) + 0.21 * np.exp(-r * 0.42)) * np.exp(
            -0.64 * gap
        )
        # Low intensity streaks on wet asphalt, aligned with the actual lamps.
        for side in (-1.0, 1.0):
            lamp = root + R @ np.array([side * 0.674, 0.73, l * 0.464])
            if lamp[1] < 0.43:
                continue
            mask = ids[(abs(x[ids] - lamp[0]) < 0.85) & (z[ids] < lamp[2])]
            wash = 0.21 * np.exp(
                -(((x[mask] - lamp[0]) / 0.37) ** 2) - ((z[mask] - lamp[2]) / 2.31) ** 2
            )
            out[idx[mask], 11:] += wash[:, None] * np.array([0.98, 0.052, 0.015]) / K0
    out[idx, 11:] = ((out[idx, 11:] * K0 + 0.5) * shade[:, None] - 0.5) / K0
    return out


def plume(t):
    sparks = []
    for j, e in enumerate(SOLVE["events"]):
        age = t - e["at"]
        if not 0 <= age <= 1.24 or e["impulse"] < 2100 or "bus" in e["pair"]:
            continue
        r = np.random.default_rng(20400 + j)
        n = 360
        q = np.zeros((n, 14), "f")
        u = age - r.uniform(0, 0.14, n)
        pos = np.array(e["point"]) + r.normal(size=(n, 3)) * [0.21, 0.17, 0.09]
        fine = np.arange(n) < 205
        v = r.normal([0.14, 1.41, 1.71], [1.7, 3.51, 1.48], (n, 3))
        v[~fine] *= 0.52
        pos += u[:, None] * v
        pos[fine, 2] -= 4.905 * u[fine] ** 2
        q[:, :3] = to_view(pos)
        q[:, 7] = 1.0
        q[fine, 3] = r.uniform(0.49, 0.99, 205) * np.clip((0.52 - u[fine]) * 3, 0, 1)
        q[fine, 4:7] = r.uniform([0.005, 0.002, 0.001], [0.063, 0.009, 0.006], (205, 3))
        q[fine, 11:] = (
            r.uniform([0.83, 0.33, 0.02], [1.0, 0.85, 0.41], (205, 3)) - 0.5
        ) / K0
        q[~fine, 4:7] = r.uniform(0.06, 0.28, (155, 3)) * np.clip(
            0.44 + u[~fine, None], 0.25, 1.4
        )
        q[~fine, 3] = 0.052 * np.clip(1.2 - u[~fine], 0, 1)
        q[~fine, 11:] = (
            r.uniform(0.28, 0.72, (155, 1)) * np.array([0.91, 0.95, 1]) - 0.5
        ) / K0
        sparks.append(q[(u > 0) & (pos[:, 2] > 0.02)])
    return sparks


def lens(i):
    def key(x, y, z, tx, ty, tz, f, roll):
        e = np.array([x, y, z])
        d = np.array([tx, ty, tz]) - e
        d /= np.linalg.norm(d)
        side = np.cross([0, 1.0, 0], d)
        side /= np.linalg.norm(side)
        down = np.cross(d, side)
        R = Rotation.from_euler("z", roll, degrees=True).as_matrix() @ np.stack(
            (side, down, d)
        )
        return e, np.array(
            [*np.c_[R, -R @ e].ravel(), f, f, W / 2, H / 2, 0.1, 240], "f"
        )

    if i < 39:
        u = i / 39
        return key(
            -10.55 + 6.6 * u,
            0.34 + 0.64 * u,
            1.24,
            -13.49 + 10.64 * u,
            1.45,
            12.9,
            1010.0 + 304 * u,
            0.88 - 1.32 * u,
        )
    if i < 76:
        u = (i - 39) / 37
        return key(
            -7.28 + 1.68 * u,
            0.83,
            0.92,
            -11.38 + 6.19 * u,
            1.57,
            14.2,
            1130.0 + 295 * u,
            -1.87 + 3.17 * u,
        )
    if i < 105:
        u = (i - 76) / 29
        return key(
            -5.85 + 10.35 * u,
            0.09 + 0.7 * u,
            1.52,
            -4.54 + 9.46 * u,
            1.26,
            13.81,
            1210.0,
            1.76 - 2.75 * u,
        )
    if i < 148:
        u = (i - 105) / 43
        return key(
            1.5 + 5.45 * u,
            -0.50 + 0.67 * u,
            1.1,
            5.3 + 9.83 * u,
            0.91,
            14.79,
            1490.0 + 185 * u,
            1.41 - 2.96 * u,
        )
    u = (i - 148) / 44
    return key(
        20.72 + 0.73 * u,
        0.58 + 0.31 * u,
        1.76,
        15.41 + 5.12 * u,
        1.05 + 0.18 * u,
        16.0,
        1740.0 + 140 * u,
        -1.27 + 2.16 * u,
    )


def frame(i, remove=None, pack=False):
    t = np.interp(i, np.arange(len(TIMES)), TIMES)
    eye, cam = lens(i)
    cars = {k: actor(k, eye, t) for k in DATA if k != remove}
    geom = [ground(cars, cam), *[a[0] for a in cars.values()], *plume(t)]
    scene = np.vstack(geom)
    if pack:
        from field import write_ply

        write_ply(O / f"arcade-{i:03d}.ply", scene)
        log(
            L / f"arcade-{i:03d}.json",
            dict(
                frame=i,
                camera=cam,
                count=len(scene),
                groups=[len(part) for part in geom],
                order=["street", *cars.keys(), "events..."],
            ),
        )
    out = draw(scene, W, H, cam)
    info = {
        k: dict(
            visual_dy=delta,
            root=origin,
            rot=R,
            front=v[13],
            aft=v[14],
            upright=v[-1],
            count=len(a),
        )
        for k, (a, origin, R, v, delta) in cars.items()
    }
    row = dict(
        frame=i,
        time=t,
        offsets={k: corrections()[k][int(i)] for k in cars},
        actors=info,
        camera=cam,
        count=len(scene),
        missing=int((out[:, :, 3] < 0.01).sum()),
        thin_fraction=float((out[:, :, 3] < 0.80).mean()),
    )
    return color(out), row, out[:, :, 4]


def main():
    full = len(sys.argv) == 1
    rows = []
    start = time.monotonic()
    for i in range(192) if full else map(int, sys.argv[1:]):
        before = time.monotonic()
        im, r, z = frame(i, pack=full and i in (62, 114))
        # Three actual perspective renders integrate a 96-degree shutter.
        if i not in (0, 38, 39, 75, 76, 104, 105, 147, 148, 191):
            for offset in (-0.13333, 0.13333):
                sample, extra, _ = frame(i + offset)
                r["missing"] += extra["missing"]
                r["thin_fraction"] = max(r["thin_fraction"], extra["thin_fraction"])
                im += sample * 0.5
            im *= 0.5
        file = PATH / f"{i:03d}.png"
        cv2.imwrite(
            str(file),
            np.uint8(im[:, :, ::-1] * 255 + 0.5),
            [cv2.IMWRITE_PNG_COMPRESSION, 2],
        )
        if not full or i % 12 == 0:
            print(
                i,
                r["missing"],
                r["thin_fraction"],
                round(time.monotonic() - start, 2),
                flush=True,
            )
        r.update(sha256=sha(file), seconds=time.monotonic() - before)
        rows.append(r)
    if full:
        assert not any(x["missing"] for x in rows)
        log(L / "arcade-aligned-cameras.json", rows)


def encode():
    rows = read(L / "arcade-aligned-cameras.json")
    assert len(rows) == 192 and len(set(x["sha256"] for x in rows)) == 192
    movie = O / "arcade.mp4"
    proc = writer(movie, W, H, audio=O / "arcade.wav")
    for i, r in enumerate(rows):
        path = PATH / f"{i:03d}.png"
        assert sha(path) == r["sha256"]
        pic = cv2.imread(str(path)).astype("f") / 255
        bloom = cv2.GaussianBlur(np.maximum(0, pic - 0.61), (0, 0), 6.45)
        fade = 0.5 + 0.5 * np.cos(np.pi * max(0, i - 179) / 13.0)
        im = np.uint8(
            np.clip(
                ((pic - 0.22) * 1.054 + 0.215 + 0.247 * bloom) * fade * 255 + 0.5,
                0,
                255,
            )
        )
        proc.stdin.write(im[:, :, ::-1].tobytes())
    checks = finish(proc, movie, 192)
    checks.update(
        audio=sha(O / "arcade.wav"),
        seconds=sum(a["seconds"] for a in rows),
        missing_pixels=sum(a["missing"] for a in rows),
        source=sha(SOURCE),
        max_thin_fraction=max(a["thin_fraction"] for a in rows),
        max_dy=max(abs(r["actors"]["black"]["visual_dy"]) for r in rows),
    )
    log(L / "arcade.json", checks)
    print(checks)


if __name__ == "__main__":
    if "encode" in sys.argv:
        encode()
    else:
        main()
