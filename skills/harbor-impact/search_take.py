"""Optional repeat of the initial-condition search. No renderer, no keyframed spins."""

from argparse import ArgumentParser
import json, random
from multiprocessing import Pool
from pathlib import Path
from solve import run


def configuration(i):
    r = random.Random(34532 + i)
    return dict(
        black=r.uniform(3.11, 4.4),
        speed=r.uniform(26, 36),
        angle=r.uniform(-0.09, 0.063),
        cg=r.uniform(0.77, 0.96),
        lag=r.uniform(12, 24),
        follow=r.uniform(1, 5),
        tail=r.uniform(19, 28),
        rear=r.uniform(-0.06, 0.06),
    )


def check(i):
    params = configuration(i)
    case, _ = run(3.8, **params)
    minz = min(row["black"][-1] for row in case["stream"])
    return dict(
        index=i,
        params=params,
        up_z=minz,
        accepted_for_review=bool(minz <= -0.78),
        collisions=[
            dict(at=e["at"], between=e["pair"])
            for e in case["events"]
            if e["impulse"] > 3000
        ],
    )


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--scan", type=Path, help="optional path, must not exist")
    p.add_argument("--jobs", type=int, default=2)
    a = p.parse_args()
    if a.scan:
        with a.scan.open("x") as fp, Pool(a.jobs) as workers:
            accepted = 0
            for row in workers.imap(check, range(900), chunksize=5):
                print(json.dumps(row), file=fp)
                accepted += int(row["accepted_for_review"])
            print(accepted, "/ 900")
    else:
        print(json.dumps(check(469), indent=2))
