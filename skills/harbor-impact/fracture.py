"""Second dynamics pass. Detached fascia, lamp and glazing fragments on a wet road."""

from sequence import SIM, LOG, OUT, sample, CARS
from solve import SPECS
import numpy as np
import mujoco as mj
import json, time


def run():
    t0 = time.monotonic()
    rng = np.random.default_rng(61422)
    specs = []
    clock = 480
    duration = 7.62
    # Avoid injecting fragments after resting contacts.
    for k, n in {0: 58, 1: 33, 2: 43, 3: 14, 5: 23, 7: 13, 8: 12, 10: 21}.items():
        e = SIM["events"][k]
        road = "road" in e["pair"]
        central = np.array(e["point"])
        central[2] = max(0.13, central[2])
        for i in range(n):
            side = rng.choice([-1, 1])
            v0 = rng.uniform(0.65, 1.08) * min(12.0, 3 + np.sqrt(e["impulse"] / 550))
            if road:
                v0 = min(v0, 6.0)
            kind = int(rng.choice([0, 1, 2, 3, 4], p=[0.29, 0.29, 0.13, 0.18, 0.11]))
            size = float(rng.uniform(0.045, 0.17) if i > 4 else rng.uniform(0.18, 0.37))
            if kind == 4:
                size *= 1.15
            p = central + rng.uniform([-0.42, -0.18, 0.022], [0.44, 0.21, 0.34])
            vel = np.array(
                [
                    v0 * side * rng.uniform(0.43, 1.11),
                    v0 * rng.uniform(-0.43, 0.84) + 3,
                    v0 * rng.uniform(0.13, 0.82),
                ]
            )
            rot = rng.uniform(-24, 24, 3)
            specs.append(
                dict(
                    event=k,
                    at=e["at"] + rng.uniform(0.0, 0.054),
                    kind=kind,
                    length=size,
                    position=p.tolist(),
                    velocity=vel.tolist(),
                    omega=rot.tolist(),
                )
            )
    xml = f'''<mujoco><option timestep="{1 / clock}" gravity="0 0 -9.81" iterations="16" integrator="implicitfast" solver="Newton" cone="pyramidal"/>
    <default><geom friction=".49 .003 .0001" solref=".014 .9" solimp=".84 .98 .006"/></default>
    <worldbody><geom name="road" type="plane" size="0 0 .2" contype="1" conaffinity="2"/>'''
    for side in (-1, 1):
        xml += f'<geom type="box" size=".9 65 .075" pos="{11.62 * side} 25 .075" contype="1" conaffinity="2"/>'
    for car in CARS:
        w, l, h = SPECS[car][:3]
        xml += f'<body name="{car}" mocap="true"><geom type="box" size="{0.43 * w} {0.5 * l - 0.52} {0.35 * h}" pos="0 0 {0.48 * h}" contype="1" conaffinity="2"/></body>'
    for i, s in enumerate(specs):
        L = s["length"]
        xml += f'''<body name="piece{i}" pos="{i} 0 400"><joint type="free" armature=".0008" damping=".00036"/><geom type="box" size="{L * 0.45} {L * 0.195} {0.007 if L < 0.12 else 0.013}" mass="{max(0.04, L * L * 3.5)}" contype="2" conaffinity="1"/></body>'''
    xml += "</worldbody></mujoco>"
    m = mj.MjModel.from_xml_string(xml)
    d = mj.MjData(m)
    arrivals = {}
    for i, s in enumerate(specs):
        arrivals.setdefault(round(s["at"] * clock), []).append(i)
    data = []
    for j in range(round(duration * clock)):
        for q, car in enumerate(CARS):
            pose = sample(car, j / clock)
            d.mocap_pos[q] = pose[:3]
            d.mocap_quat[q] = pose[3:7]
        for i in arrivals.get(j, []):
            s = specs[i]
            d.qpos[7 * i : 7 * i + 3] = s["position"]
            d.qvel[6 * i : 6 * i + 3] = s["velocity"]
            d.qvel[6 * i + 3 : 6 * i + 6] = s["omega"]
        if j % 5 == 0:
            data.append(d.qpos.reshape(-1, 7).copy())
        mj.mj_step(m, d)
    data = np.array(data, dtype="f")
    assert (
        np.isfinite(data).all()
        and max(data[-1, :, 2]) < 0.10
        and not any(w.number for w in d.warning)
    ), "Unstable fragment solve"
    OUT.mkdir(exist_ok=True)
    np.savez_compressed(OUT / "debris.npz", trajectory=data)
    report = dict(
        version=mj.__version__,
        seed=61422,
        rigid_count=len(specs),
        samples_per_sec=clock // 5,
        hz=clock,
        frames=len(data),
        seconds=time.monotonic() - t0,
        final_under_10cm=int(np.sum(data[-1, :, 2] < 0.10)),
        peak_height=max(
            float(data[int(s["at"] * 96) + 2 :, i, 2].max())
            for i, s in enumerate(specs)
        ),
        specs=specs,
    )
    print({k: v for k, v in report.items() if k != "specs"})
    (LOG / "debris.json").write_text(json.dumps(report, indent=1))


if __name__ == "__main__":
    run()
