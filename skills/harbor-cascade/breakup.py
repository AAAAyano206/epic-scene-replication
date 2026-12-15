"""One-way secondary rigid dynamics, simulated against the ten moving chassis."""

from reel import SECONDARY, SOLVER, Take, LOG, OUT, write, sha
import mujoco as mj
import numpy as np
import time
from solve import SPECS


def rotate(q, p):
    out = np.zeros(3)
    mj.mju_rotVecQuat(out, np.asarray(p, dtype=float), q)
    return out


def run():
    start = time.monotonic()
    take = Take()
    rng = np.random.default_rng(171294)
    parts = []
    seen = set()
    for e in take.events:
        if (
            e["at"] < 4.7
            or e["impulse"] < 4700
            or not set(e["pair"]) <= take.tracks.keys()
        ):
            continue
        key = tuple(sorted(e["pair"]))
        if key in seen:
            continue
        seen.add(key)
        speed = np.sqrt(e["impulse"] / 330)
        for j in range(round(np.clip(speed * 2.7, 10, 24))):
            length = rng.uniform(0.024, 0.117) if j >= 3 else rng.uniform(0.14, 0.31)
            size = [
                length * 0.5,
                length * rng.uniform(0.084, 0.23),
                0.0035 if length < 0.12 else 0.008,
            ]
            v = rng.uniform([-1.0, -0.48, 0.23], [1.0, 0.48, 0.92]) * speed
            v[1] += np.mean([take.sample(k, e["at"])[8] for k in key]) * 0.63
            loc = np.array(e["point"]) + rng.uniform(
                [-0.35, -0.19, 0.01], [0.35, 0.19, 0.32]
            )
            parts.append(
                dict(
                    pair=key,
                    at=e["at"] + rng.uniform(0, 0.062),
                    pos=loc.tolist(),
                    q=[1.0, 0, 0, 0],
                    vel=v.tolist(),
                    spin=rng.uniform(-25, 25, 3).tolist(),
                    size=size,
                    mass=max(0.024, length**2 * 1.7),
                    kind=int(rng.choice([0, 1, 2, 3], p=[0.43, 0.19, 0.16, 0.22])),
                )
            )
    # The original fitted panel is released, then driven by a free rigid body.
    for car, part, centre, size, mass, kick, spin in [
        (
            "a0",
            "bonnet_body",
            (0, 1.63, 0.85),
            (0.642, 0.51, 0.047),
            12.6,
            (-3.7, -3.3, 4.65),
            (6.4, 2.9, 1.8),
        ),
        (
            "b0",
            "mirror_R",
            (0.853, 0.73, 1.035),
            (0.089, 0.055, 0.076),
            0.91,
            (5.7, 1.1, 4.2),
            (15.6, 9.0, 1.9),
        ),
        (
            "a2",
            "mirror_L",
            (-0.853, 0.73, 1.035),
            (0.089, 0.055, 0.076),
            0.9,
            (-5.0, -4.3, 5.65),
            (9.0, 14.0, -3.7),
        ),
        (
            "b2",
            "bonnet_body",
            (0, 1.63, 0.85),
            (0.642, 0.51, 0.047),
            12,
            (2.3, -1.0, 3.4),
            (5.0, 1.9, -0.83),
        ),
    ]:
        event = take.hits(car)[0]
        t = event["at"] + 0.036
        row = take.sample(car, t)
        pos = row[:3] + rotate(row[3:7], centre)
        vel = row[7:10] + rotate(row[3:7], kick)
        parts.append(
            dict(
                pair=event["pair"],
                at=t,
                pos=pos.tolist(),
                q=row[3:7].tolist(),
                vel=vel.tolist(),
                spin=spin,
                size=size,
                mass=mass,
                kind="release",
                car=car,
                part=part,
                centre=centre,
            )
        )
    hz = 480

    def fmt(vec):
        return " ".join(str(float(v)) for v in vec)

    xml = f'''<mujoco><option timestep="{1 / hz}" gravity="0 0 -9.81" iterations="20" integrator="implicitfast" solver="Newton"/>
    <default><geom friction=".55 .006 .0007" solref=".011 .93" solimp=".86 .986 .006"/></default>
    <worldbody><geom name="street" type="plane" size="0 0 .2" contype="1" conaffinity="2"/>'''
    for side in (-1, 1):
        xml += f'<geom type="box" size=".92 64 .082" pos="{11.62 * side} 28 .082" contype="1" conaffinity="2"/>'
    for k in take.tracks:
        w, l, h = (
            SPECS[k][:3]
            if k in SPECS
            else [take.specs[k][a] for a in ("width", "length", "height")]
        )
        xml += f'<body name="{k}" mocap="true"><geom type="box" size="{w * 0.428} {l * 0.5 - 0.48} {h * 0.205}" pos="0 0 {h * 0.32}" contype="1" conaffinity="2"/><geom type="box" size="{w * 0.35} {l * 0.214} {h * 0.193}" pos="0 -.19 {h * 0.713}" contype="1" conaffinity="2"/></body>'
    for i, p in enumerate(parts):
        xml += f'<body name="shell{i}" pos="{i} 0 300"><joint type="free" armature=".0007" damping=".0005"/><geom type="box" size="{fmt(p["size"])}" mass="{p["mass"]}" contype="2" conaffinity="1"/></body>'
    xml += "</worldbody></mujoco>"
    (LOG / (SECONDARY + ".xml")).write_text(xml)
    model = mj.MjModel.from_xml_string(xml)
    data = mj.MjData(model)
    arrival = {}
    for i, p in enumerate(parts):
        arrival.setdefault(round(p["at"] * hz), []).append(i)
    history = []
    first = 4.70
    for j in range(round(first * hz), round(9.2 * hz) + 1):
        for i, k in enumerate(take.tracks):
            row = take.sample(k, j / hz)
            data.mocap_pos[i] = row[:3]
            data.mocap_quat[i] = row[3:7]
        for i in arrival.get(j, []):
            p = parts[i]
            data.qpos[i * 7 : i * 7 + 7] = [*p["pos"], *p["q"]]
            data.qvel[i * 6 : i * 6 + 6] = [*p["vel"], *p["spin"]]
        if (j - round(first * hz)) % 5 == 0:
            history.append(data.qpos.reshape(-1, 7).copy())
        mj.mj_step(model, data)
    h = np.array(history, dtype="f")
    peaks = [
        float(h[int(np.ceil((p["at"] - first) * 96)) + 1 :, i, 2].max())
        for i, p in enumerate(parts)
    ]
    assert (
        np.isfinite(h).all()
        and max(peaks) < 15
        and not any(w.number for w in data.warning)
    ), max(peaks)
    np.savez_compressed(OUT / (SECONDARY + ".npz"), poses=h)
    summary = dict(
        source=sha(SOLVER),
        engine=mj.__version__,
        seed=171294,
        hz=hz,
        samples=96,
        first=first,
        rigid_count=len(parts),
        groups=len(seen),
        highest_m=max(peaks),
        released=[
            (p["car"], p["part"], round(p["at"], 4), round(peaks[i], 3))
            for i, p in enumerate(parts)
            if p["kind"] == "release"
        ],
        seconds=time.monotonic() - start,
    )
    print(summary)
    write(LOG / (SECONDARY + ".json"), dict(**summary, parts=parts))


if __name__ == "__main__":
    run()
