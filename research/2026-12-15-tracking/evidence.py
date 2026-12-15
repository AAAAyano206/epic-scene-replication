"""Generate contact sheets, input hashes and per-pass accounting without accessing a service."""

import hashlib
import json
import subprocess as sp
from pathlib import Path

P = Path(__file__).resolve().parent
R = P.parents[1]
L = P / "logs"
O = P / "outputs"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def make_sheet(name, frames, filters, tile):
    sel = "+".join(f"eq(n,{i})" for i in frames)
    sp.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-y",
            "-i",
            O / "quarter.mp4",
            "-vf",
            f"select='{sel}',{filters},tile={tile}:padding=3",
            "-q:v",
            "2",
            "-frames:v",
            "1",
            "-update",
            "1",
            P / "shots" / name,
        ],
        check=True,
    )


def sheets():
    make_sheet(
        "ride.jpg", [0, 88, 188, 200, 354, 474], "scale=672:336:flags=lanczos", "2x3"
    )
    make_sheet(
        "angle.jpg", list(range(0, 24, 2)), "crop=820:832:424:56,scale=320:-2", "4x3"
    )
    make_sheet(
        "travel.jpg", [166, 188, 200, 332, 354, 366], "crop=636:206:608:0", "3x2"
    )
    make_sheet(
        "contact.jpg",
        [12, 118, 188, 240, 354, 465],
        "crop=720:216:580:734,scale=538:-2",
        "2x3",
    )
    make_sheet("same-time.jpg", [56], "scale=1400:-2", "1x1")


def track():
    rec = {}
    for d in sorted([*L.glob("proof-*"), *(L / "test").glob("*")]):
        rows = [
            json.loads(line)
            for f in d.glob("*.jsonl")
            for line in f.read_text().splitlines()
        ]
        if rows:
            rec[d.name] = dict(
                frames=len(rows), seconds=round(sum(r["seconds"] for r in rows), 4)
            )
    out = dict(
        reviews=rec,
        other_frames=sum(v["frames"] for k, v in rec.items() if k != "first"),
        other_frame_seconds=round(
            sum(v["seconds"] for k, v in rec.items() if k != "first"), 4
        ),
    )
    out["final_frame_seconds"] = json.loads((L / "delivery.json").read_text())[
        "sum_frame_seconds"
    ]
    (L / "accounting.json").write_text(json.dumps(out, indent=2) + "\n")
    print(out)


def files():
    rows = []
    for p in [
        R / ".runtime/tracking/car.glb",
        R / ".runtime/tracking/london.hdr",
        *[
            R / ".runtime/aftershock" / f
            for f in [
                "dark_brick_wall_diff.jpg",
                "asphalt_02_diff.jpg",
                "asphalt_02_disp.jpg",
            ]
        ],
        O / "world.blend",
        O / "rejected.mp4",
        *sorted((P / "shots").glob("*.jpg")),
    ]:
        rows.append(
            dict(path=str(p.relative_to(R)), bytes=p.stat().st_size, sha256=sha(p))
        )
    (L / "media.json").write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    sheets()
    track()
    files()
