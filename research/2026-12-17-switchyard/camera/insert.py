"""B-unit photography on the same 64 second physical clock.

Every interval is half-open.  The final collision stays on the uninterrupted
master and therefore has no secondary-camera insert.
"""
from __future__ import annotations

import math
import numpy as np


# name, first 24 fps frame, excluded last frame
CUTS = [
    ("twins", 30, 84),
    ("side-entry", 94, 133),
    ("junction-pileup", 151, 194),
    ("wheel", 198, 225),
    ("vault-face", 260, 285),
    ("corner-one", 309, 389),
    ("crossfire", 434, 472),
    ("flyby", 516, 555),
    ("overhead-split", 609, 664),
    ("wheel-sparks", 683, 709),
    ("corner-two", 766, 847),
    ("pursuer", 914, 958),
    ("helicopter", 967, 1014),
    ("street-wide", 1056, 1098),
    ("ambush",1112,1209),
    ("escape",1380,1427),
    ("last-bridge",1450,1536)
]


def mode(frame: int) -> tuple[str | None, float]:
    for name, first, last in CUTS:
        if first <= frame < last:
            return name, (frame - first) / max(last - first - 1, 1)
    return None, 0.0


def _pose(row: np.ndarray, offset) -> np.ndarray:
    yaw = float(row[3])
    right = np.array([math.cos(yaw), math.sin(yaw)])
    forward = np.array([-math.sin(yaw), math.cos(yaw)])
    x, y, z = offset
    return np.r_[row[:2] + right * x + forward * y, z]


def _aim(row: np.ndarray, offset) -> np.ndarray:
    return _pose(row, offset)


def camera(state: np.ndarray, t: float):
    index = int(np.clip(round(t * 120.0), 0, len(state) - 1))
    rows = state[index]
    name, u = mode(round(t * 24.0))
    if name is None:
        raise ValueError((name, t))
    gold, blue, vault = rows[:3]

    if name == "twins":
        # Begin facing both grilles from a lead car rather than following the safe.
        mid=(gold[:2]+blue[:2])*.5
        return np.r_[mid+[2.5-4.5*u,13.6+2.8*u],1.18+1.95*u], np.r_[mid+[0,-.6],1.12], 32., .35-1.3*u
    if name == "wheel":
        return _pose(blue, [-2.62, 1.96 - 1.0 * u, 0.37]), _aim(blue, [-0.88, 1.47, 0.45]), 34.0, 2.4
    if name == "side-entry":
        # Fixed high witness of police2/3 entering from opposite side streets.
        # At 4.1 s the blockade owns frame; the tow rig enters the foreground
        # from 4.5 s, making the cause/effect legible before the 6.53 s impact.
        targets = rows[[2, 5, 6], :3]
        aim = np.mean(targets, axis=0)
        aim[2] = 1.0
        return np.array([0.0, 85.0, 20.0]), aim, 18.0, -0.25
    if name == "junction-pileup":
        # A fixed witness camera holds the entire first four-car collision.
        # It deliberately stays with the wrecks after the tow rig exits.
        police = rows[3:7, :3]
        aim = np.mean(police, axis=0)
        aim[2] = 1.0
        eye = np.array([-12.2, 136.2, 5.4])
        return eye, aim, 25.0, -0.35
    if name == "vault-face":
        return _pose(vault, [-1.74 + 3.1 * u, -4.3, 0.47]), _aim(vault, [0.0, -1.47, 1.09]), 28.0, -1.3 + 2.6 * u
    if name in ("corner-one", "corner-two"):
        # A fixed camera sees the direction of travel change by ninety degrees.
        aim = np.r_[gold[:2]*.25+blue[:2]*.25+vault[:2]*.5,1.2]
        if name == "corner-one":
            return np.array([-9.+u*3,312.,8.4]),aim,29.-5.*np.sin(math.pi*u),-.9
        return np.array([352.-2*u,288.,9.1+2*u]),aim,29.-5.*np.sin(math.pi*u),.65
    if name == "crossfire":
        return _pose(blue,[3.94,5.3-3.2*u,1.06]), _aim(blue,[0.,-.36,1.02]), 27.,-1.42
    if name == "flyby":
        # Fixed road-level position sampled at the centre of this insert.
        middle = state[int(np.clip(round(0.5 * (516 + 555) / 24 * 120), 0, len(state) - 1)), 2]
        eye = _pose(middle, [-8.8, 3.2, 0.48])
        return eye, _aim(vault, [0.0, -1.0 + 8.0 * u, 0.90]), 21.0, 0.6
    if name == "overhead-split":
        eye = _pose(vault, [-2.0 + 4.0 * u, -19.0, 41.0])
        return eye, _aim(vault, [0.0, 5.0, 0.3]), 30.0, -0.8 + 1.6 * u
    if name == "wheel-sparks":
        return _pose(gold, [-2.85, -1.26 - .78*u, 0.43]), _aim(gold, [-.95,-1.42,.42]), 28.0, -2.8
    if name == "pursuer":
        mid=(gold[:2]+blue[:2])*.5
        return np.r_[mid+[-8.+u*5.,12.8-2*u],1.12],np.r_[mid+[0,-.5],.92],26.,-1.2+.88*u
    if name == "ambush":
        # Same waiting units which later roll. Establish both cars and their quarry.
        aim=rows[11:13,:2].mean(axis=0)*.82+vault[:2]*.18
        return np.r_[aim+[-11.,-22.5+5*u],8.6-4.3*u],np.r_[aim,1.15],24.+3.*u,.8
    if name == "escape":
        mid=(gold[:2]+blue[:2])*.5
        return np.r_[mid+[15.3+u*3,3.-7.*u],1.7-u*.72],np.r_[mid,1.05],34.,-.6
    if name == "last-bridge":
        # Leave the wrecks behind and open out along the eastbound escape street.
        mid=(gold[:2]+blue[:2])*.5
        return np.r_[mid+[-38.-u*49.,-9.+u*5],46.+39.*u],np.r_[mid+[6,0],1.0],33.-u*5.,-.75+u*.84
    if name == "helicopter":
        # Both the lens and the complete sightline stay over the northbound
        # street. A diagonal boom on the prior pass looked into a high-rise.
        eye=np.array([335.5 + 9. * u, vault[1] - 35. + 4. * u, 94.-8.*u])
        aim=np.array([340.,vault[1]+18.,.63])
        return eye, aim, 30., -3.+4.*u
    if name == "street-wide":
        eye = _pose(vault, [-11.5, -18.0, 12.5])
        return eye, _aim(vault, [0.0, 10.0, 0.8]), 22.0, -0.45
    raise ValueError((name, t))


if __name__ == "__main__":
    import sys
    all_frames = "all" in sys.argv
    frames = []
    for _, first, last in CUTS:
        frames.extend(range(first, last) if all_frames else (first, (first + last) // 2, last - 1))
    print(",".join(map(str, frames)))
