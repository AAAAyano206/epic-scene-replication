"""Extract exact decoded frames from a new wide take for endpoint conditioning."""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("name")
    p.add_argument("start", type=int)
    p.add_argument("end", type=int)
    a = p.parse_args()
    if not re.fullmatch("[a-z][a-z0-9-]*", a.name) or not 0 <= a.start < a.end < 144:
        p.error("Need a valid take and an ordered pair of frame indices in [0,143].")
    movie = a.folder / "outputs" / (a.name + ".mp4")
    meta = json.loads((a.folder / "logs" / (a.name + ".json")).read_text())
    if hashlib.sha256(movie.read_bytes()).hexdigest() != meta["sha256"]:
        p.error("Source hash differs from H3 receipt.")
    frames = []
    for index in (a.start, a.end):
        dest = movie.with_name(f"{a.name}-{index}.png")
        png = subprocess.check_output(
            [
                "ffmpeg",
                "-nostdin",
                "-loglevel",
                "error",
                "-i",
                str(movie),
                "-vf",
                f"select=eq(n\\,{index})",
                "-frames:v",
                "1",
                "-f",
                "image2pipe",
                "-vcodec",
                "png",
                "-",
            ]
        )
        if not png or dest.exists() and dest.read_bytes() != png:
            p.error("Empty frame or output conflict")
        if not dest.exists():
            dest.write_bytes(png)
        frames.append(
            {
                "frame": index,
                "at_seconds": index / 24,
                "path": dest.name,
                "sha256": hashlib.sha256(png).hexdigest(),
            }
        )
    (a.folder / "logs" / f"{a.name}-{a.start}-{a.end}-pair.json").write_text(
        json.dumps(
            {"source": movie.name, "sha256": meta["sha256"], "frames": frames}, indent=2
        )
        + "\n"
    )
    print(" ".join(str(movie.parent / row["path"]) for row in frames))


if __name__ == "__main__":
    main()
