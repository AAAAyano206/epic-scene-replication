"""The film clock is monotonic, shared by camera, body, deformation and audio."""

import json, hashlib, sys, os
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
for d in ["harbor-aftershock", "harbor-impact", "harbor-city"]:
    sys.path.append(str(ROOT / "skills" / d))
import sequence as old

BASE = ROOT / "research/2026-12-14-harbor-cascade"
LOG = BASE / "logs"
OUT = BASE / "outputs"
CACHE = ROOT / ".runtime/cascade"
# This switch selects a complete independent branch, including every mesh
# and secondary effect. No cached trajectory is shared between the two runs.
CONTROL = os.environ.get("CASCADE_REMOVE", "")
if CONTROL not in ("", "a1"):
    raise ValueError("only control a1 is defined")
SOLVER = LOG / ("counter-a1.json" if CONTROL else "pileup.json")
SECONDARY = "secondary-control" if CONTROL else "secondary"
PREV = BASE.parent / "2026-12-14-harbor-aftershock"
SOURCE = PREV / "outputs/sill-fix.blend"
for d in (LOG, OUT, CACHE, BASE / "shots"):
    d.mkdir(parents=True, exist_ok=True)


def read(p):
    return json.loads(p.read_text())


def write(p, d):
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2, default=str) + "\n")


def sha(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


FILM = [
    *old.CUTS[:11],
    (290, 3.98, "slide"),
    (308, 4.67, "tailback"),
    (333, 5.225, "crossfire"),
    (352, 5.58, "second"),
    (366, 5.861, "sandwich"),
    (393, 6.476, "rush"),
    (422, 7.18, "escape"),
    (450, 7.855, "aftermath"),
    (480, 9.13, "out"),
]
COUNT = FILM[-1][0]
TIMES = np.interp(np.arange(COUNT), [i for i, _, _ in FILM], [t for _, t, _ in FILM])


def frame(t):
    return float(np.interp(t, TIMES, np.arange(COUNT)))


def shots():
    for (i, a, n), (j, b, _) in zip(FILM, FILM[1:]):
        yield n, i, j, a, b


def shot(i):
    return next(n for n, a, b, *_ in shots() if a <= i < b)


class Take:
    def __init__(self, source=SOLVER):
        self.src = read(source)
        self.events = self.src["events"]
        self.specs = {p["name"]: p for p in self.src["extra_specs"]}
        self.tracks = {}
        for k in self.src["starts"]:
            stream = np.array([sample[k] for sample in self.src["stream"]])
            if stream.shape[1] == 20:
                stream = np.c_[stream[:, :10], stream[:, 13:]]
            assert stream.shape[1] == 17
            self.tracks[k] = stream
        assert self.src["duration"] >= TIMES[-1]
        self.paths = {
            k: np.array([self.sample(k, t) for t in TIMES])
            for k in [*self.tracks, "red"]
        }

    def sample(self, k, t):
        if k == "red" or t < 0 and k not in self.specs:
            return old.sample(k, t)
        if t < 0:
            spec = self.specs[k]
            row = self.tracks[k][0].copy()
            row[:3] += t * row[7:10]
            row[12:16] = -t * spec["speed"] / spec["wheel_radius"]
            return row
        stream = self.tracks[k]
        i = min(len(stream) - 1.000001, t * self.src["samples"])
        a = int(i)
        row = stream[a] + (i - a) * (stream[a + 1] - stream[a])
        row[3:7] /= np.linalg.norm(row[3:7])
        return row

    def hits(self, k):
        return [
            e
            for e in self.events
            if k in e["pair"]
            and e["impulse"] > 650
            and set(e["pair"]) <= set(self.tracks)
        ]


if __name__ == "__main__":
    take = Take()
    write(
        LOG / "cut.json",
        [
            dict(name=n, start=i, end_exclusive=j, physics_in=a, physics_out=b)
            for n, i, j, a, b in shots()
        ],
    )
    for e in take.events:
        if e["impulse"] > 2500:
            print(
                round(frame(e["at"])), round(e["at"], 3), e["pair"], int(e["impulse"])
            )
