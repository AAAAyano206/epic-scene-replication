"""Harbour pile-up. SI units, Y down the street. No orientation keys or launch forces."""

import argparse, json, math, time
from pathlib import Path
import numpy as np
import mujoco as mj

BASE = Path(__file__).resolve().parents[2] / "research/2026-12-14-harbor-impact"
HZ = 480
DT = 1 / HZ
NAMES = ["black", "silver", "bus", "amber"]
# width, length, height, COM height, chassis mass, wheel radius, half wheelbase
SPECS = {
    "black": (2.0, 4.9, 1.78, 0.82, 2120, 0.39, 1.45),
    "silver": (1.90, 4.65, 1.45, 0.58, 1490, 0.34, 1.38),
    "bus": (2.50, 10.5, 3.15, 1.3, 11500, 0.49, 2.82),
    "amber": (1.93, 4.70, 1.32, 0.55, 1510, 0.40, 1.4),
}


def xyz(items):
    return " ".join(f"{v:.8f}" for v in items)


def world(
    black=3.85,
    silver=5.40,
    speed=28.0,
    cg=0.82,
    rear=0.0,
    angle=0.0,
    follow=3.8,
    lag=18.0,
    tail=23.0,
    offset=0.0,
    triplip=0.0,
    gate=0.0,
    busx=5.55,
):
    entries = dict(
        black=(black, 0, speed, angle),
        silver=(silver, 16, 6.0, rear),
        bus=(busx, 26.2, 2.2, 0),
        amber=(follow, -lag, tail, 0),
    )
    xml = f'''<mujoco><compiler angle="radian" inertiafromgeom="auto"/>
    <option timestep="{DT}" gravity="0 0 -9.81" solver="Newton" iterations="35" integrator="implicitfast" cone="elliptic" tolerance="1e-8"/>
    <default><geom friction=".49 .005 .001" solref=".007 1." solimp=".85 .98 .009" condim="3"/></default>
    <worldbody><geom name="road" type="plane" size="0 0 .2" friction=".56 .003 .001"/>'''
    for side in (-1, 1):
        xml += f'<geom name="curb{side}" type="box" size="1.1 80 .075" pos="{11.82 * side} 15 .075"/>'
    if triplip:
        xml += f'<geom name="lip" type="box" size=".37 1.65 .11" pos="{gate} 14.9 {triplip / 2 - 0.11}" euler="{math.atan(triplip / 3.3)} 0 0"/>'
    for car, (x, y, v, r) in entries.items():
        w, l, h, z, mass, radius, wb = SPECS[car]
        if car == "black":
            z = cg
        bus = car == "bus"
        a = w / 2
        b = l / 2
        inertia = [
            mass * k * 0.078 for k in (l * l + h * h, w * w + h * h, w * w + l * l)
        ]
        xml += f'''<body name="{car}" pos="{x} {y} .002" euler="0 0 {r}"><freejoint name="{car}"/>
        <inertial pos="0 0 {z}" mass="{mass}" diaginertia="{xyz(inertia)}"/>'''

        def box(label, center, size, rot=0.0, traits=""):
            return f'<geom type="box" name="{car}.{label}" size="{xyz(size)}" pos="{xyz(center)}" euler="{rot} 0 0" {traits}/>'

        belt = 1.1 if car == "black" else (0.89 if not bus else 1.25)
        xml += box(
            "sill",
            (0, 0, (belt + 0.18) / 2),
            (a * 0.972, b - (0.11 if bus else 0.53), (belt - 0.18) / 2),
        )
        xml += box(
            "roof",
            (0, -0.1 if bus else -0.19, (belt + h) / 2),
            (
                a * (0.99 if bus else 0.82),
                b - 0.12 if bus else (1.54 if car == "black" else 1.08),
                (h - belt) / 2,
            ),
        )
        # The ends can collapse longitudinally. Joint friction resists plastic travel;
        # no return spring. Each flap transmits reaction forces to its own chassis.
        for side in (-1, 1):
            label = "bow" if side > 0 else "aft"
            if bus:
                xml += box(label, (0, side * (b - 0.10), 0.65), (a, 0.10, 0.44))
                continue
            xml += f'''<body name="{car}.{label}" pos="0 0 0">
            <joint name="{car}.{label}" type="slide" axis="0 {-side} 0" limited="true" range="0 .46" solreflimit=".005 1" frictionloss="{103000 if car == "black" else 75000}" damping="6200" armature="25"/>
            <inertial pos="0 {side * (b - 0.32)} .6" mass="48" diaginertia="20 24 30"/>'''
            if car == "silver" and side == -1:
                xml += box(label, (0, -b + 0.34, 0.47), (a * 0.96, 0.32, 0.21))
                xml += box(
                    "deck",
                    (0, -b + 0.60, 0.80),
                    (a * 0.965, 0.622, 0.129),
                    0.428 + offset,
                )
            else:
                xml += box(
                    label,
                    (0, side * (b - 0.335), (0.24 + belt) / 2),
                    (a * 0.961, 0.335, (belt - 0.24) / 2),
                )
            xml += "</body>"
        for i, (sgn, sgy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
            xml += f'''<body name="{car}.wheel{i}" pos="{sgn * (a - 0.153)} {sgy * wb} {radius}">
            <joint type="hinge" axis="1 0 0" name="{car}.wheel{i}" damping=".032"/>
            <geom type="sphere" name="{car}.tire{i}" size="{radius}" mass="{69 if bus else 21}" friction=".79 .008 .001" solref=".009 1" contype="2" conaffinity="0"/>
            </body>'''
        xml += "</body>"
    xml += "</worldbody></mujoco>"
    xml = (
        xml.replace('name="road"', 'name="road" conaffinity="3"')
        .replace('name="curb', 'conaffinity="3" name="curb')
        .replace('name="lip"', 'conaffinity="3" name="lip"')
    )
    return xml, entries


def run(duration=5.0, verbose=False, **params):
    xml, entries = world(**params)
    m = mj.MjModel.from_xml_string(xml)
    d = mj.MjData(m)
    for car, (x, y, v, angle) in entries.items():
        d.joint(car).qvel[:3] = [-math.sin(angle) * v, math.cos(angle) * v, 0]
        for i in range(4):
            d.joint(f"{car}.wheel{i}").qvel[0] = -v / SPECS[car][5]
    ids = [m.body(n).id for n in NAMES]
    geom = [m.geom(i).name.split(".")[0] for i in range(m.ngeom)]
    names = [m.geom(i).name for i in range(m.ngeom)]
    mj.mj_forward(m, d)
    ev = {}
    stream = []
    force = np.zeros(6)
    for step in range(round(HZ * duration) + 1):
        t = step * DT
        if step % 5 == 0:
            data = {}
            for i, car in zip(ids, NAMES):
                data[car] = [
                    *d.xpos[i],
                    *d.xquat[i],
                    *d.joint(car).qvel[:3],
                    *(
                        float(d.joint(car + "." + end).qpos[0]) if car != "bus" else 0.0
                        for end in ("bow", "aft")
                    ),
                    *(
                        float(d.joint(car + ".wheel" + str(k)).qpos[0])
                        for k in range(4)
                    ),
                    d.xmat[i, 8],
                ]
            stream.append(data)
            if verbose and step % 120 == 0:
                print(
                    round(t, 2),
                    *(
                        f"{k}: "
                        + ",".join(str(round(x, 2)) for x in [*v[:3], v[-1], *v[10:12]])
                        for k, v in data.items()
                    ),
                )
        mj.mj_step(m, d)
        for j, c in enumerate(d.contact):
            a, b = c.geom
            if geom[a] == geom[b]:
                continue
            if geom[a] == "road" and ".tire" in names[b]:
                continue
            if geom[b] == "road" and ".tire" in names[a]:
                continue
            mj.mj_contactForce(m, d, j, force)
            jn = force[0] * DT
            if jn < 0.01:
                continue
            pair = tuple(sorted([geom[a], geom[b]]))
            key = "-".join(pair)
            if key not in ev:
                ev[key] = []
            if not ev[key] or t - ev[key][-1]["last"] > 0.09:
                ev[key].append(
                    dict(
                        at=t,
                        last=t,
                        point=list(c.pos),
                        pair=pair,
                        parts=[names[a], names[b]],
                        impulse=0.0,
                        peak=0.0,
                        depth=0.0,
                    )
                )
            row = ev[key][-1]
            row["impulse"] += jn
            row["last"] = t
            row["depth"] = max(row["depth"], -c.dist)
            if jn > row["peak"]:
                row["peak"] = jn
                row["peak_t"] = t
                row["peak_p"] = list(c.pos)
                row["peak_parts"] = [names[a], names[b]]
    events = sorted(
        [e for group in ev.values() for e in group if e["impulse"] > 75],
        key=lambda e: e["at"],
    )
    return dict(
        engine="MuJoCo " + mj.__version__,
        hz=HZ,
        samples=HZ // 5,
        params=params,
        starts=entries,
        events=events,
        stream=stream,
    ), xml


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--params", default="{}")
    p.add_argument("--write", action="store_true")
    p.add_argument("--duration", type=float, default=5)
    a = p.parse_args()
    st = time.monotonic()
    result, xml = run(a.duration, True, **json.loads(a.params))
    for row in result["events"]:
        print(row)
    print(time.monotonic() - st)
    if a.write:
        (BASE / "logs/simulation.json").write_text(json.dumps(result))
        (BASE / "logs/dynamics.xml").write_text(xml)
