"""Join three verified takes at their native framing. No fades, titles or new frames."""

import argparse
import json
import subprocess
from pathlib import Path

from review import checksum, review

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("folder", type=Path)
p.add_argument("names", nargs=3)
a = p.parse_args()
logs = a.folder / "logs"
outputs = a.folder / "outputs"
args = []
filters = []
manifest = {}
for index, (scene, name) in enumerate(zip(("city", "bend", "night"), a.names)):
    if name.split("-")[0] != scene or not name.replace("-", "").isalnum():
        p.error("Pass the chosen city, bend and night takes in order")
    data = json.loads((logs / f"{name}-review.json").read_text())
    video = outputs / data["video"]
    if (
        checksum(video) != data["display"]["sha256"]
        or int(data["display"]["video"]["nb_frames"]) != 144
    ):
        p.error("Check media and run review.py first")
    args.extend(["-i", str(video)])
    filters.extend(
        [
            f"[{index}:v]setpts=PTS-STARTPTS[v{index}]",
            f"[{index}:a]atrim=duration=6,asetpts=PTS-STARTPTS[a{index}]",
        ]
    )
    manifest[scene] = {
        "file": video.name,
        "sha256": checksum(video),
        "start_s": 6 * index,
    }
filters.append("[v0][a0][v1][a1][v2][a2]concat=n=3:v=1:a=1[v][a]")
movie = outputs / "three-roads.mp4"
if movie.exists():
    p.error("Reel already exists")
tmp = movie.with_suffix(".part.mp4")
subprocess.run(
    [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-y",
        *args,
        "-filter_complex",
        ";".join(filters),
        "-map",
        "[v]",
        "-map",
        "[a]",
        "-c:v",
        "libx264",
        "-threads",
        "3",
        "-crf",
        "14",
        "-preset",
        "fast",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        str(tmp),
    ],
    check=True,
)
result = review(tmp)
if int(result["video"]["nb_frames"]) != 432 or any(
    abs(float(result[k]["duration"]) - 18) > 0.005 for k in ["audio", "video"]
):
    raise ValueError("Check reel duration")
tmp.replace(movie)
(logs / "reel.json").write_text(
    json.dumps({"inputs": manifest, "output": result}, indent=2) + "\n"
)
print(movie, result["video"]["duration"], result["cut_candidates"])
