"""Inventory masters and executions. Decode whole video files and count unique frame numbers."""

import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
D = "2026-12-14-harbor-"
dirs = {k: ROOT / "research" / (D + k) for k in ["city", "views", "motion", "transfer"]}


def read(f):
    return json.loads(f.read_text())


def write(p, value):
    p.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def probe(p):
    streams = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(p)]
        )
    )["streams"]
    video = next((a for a in streams if a["codec_type"] == "video"), None)
    sound = next((a for a in streams if a["codec_type"] == "audio"), None)
    media = {}
    if video:
        media.update(
            size=[video["width"], video["height"]],
            fps=video["r_frame_rate"],
            frames=int(video["nb_frames"]),
            seconds=float(video["duration"]),
        )
        if p.stem.endswith("6s") or p.stem in ("roads", "methods"):
            assert media["frames"] == 144 and media["seconds"] == 6.0, p
        if p.stem == "harbor-18s":
            assert media["frames"] == 432 and media["seconds"] == 18, p
    if sound:
        media.update(
            audio=sound["codec_name"],
            channels=sound["channels"],
            audio_seconds=float(sound["duration"]),
        )
    cmd = ["ffmpeg", "-nostdin", "-nostats", "-v", "info", "-xerror", "-i", str(p)]
    if video:
        cmd += ["-map", "0:v"]
    if sound:
        cmd += ["-map", "0:a", "-af", "ebur128=peak=true:framelog=verbose"]
    cmd += ["-f", "null", "-"]
    proc = subprocess.run(
        cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True
    )
    if proc.returncode:
        raise RuntimeError(proc.stderr[-700:])
    media["full_decode_ok"] = True
    if sound:
        for label, pattern in [
            ("lufs", r"I:\s*([\d.\-]+) LUFS"),
            ("true_peak_dbtp", r"Peak:\s*([\d.\-]+) dBFS"),
        ]:
            matches = re.findall(pattern, proc.stderr)
            if matches:
                media[label] = float(matches[-1])
    return media


inventory = []
renders = {}
runs = []
for key, d in dirs.items():
    files = sorted(
        path
        for path in (d / "outputs").rglob("*")
        if path.suffix in [".mp4", ".wav", ".blend"] and path.is_file()
    )
    for p in files:
        row = dict(
            path=str(p.relative_to(ROOT)), bytes=p.stat().st_size, sha256=digest(p)
        )
        if p.suffix != ".blend":
            row.update(probe(p))
        inventory.append(row)
    for p in sorted(d.rglob("receipts.jsonl")):
        entries = [json.loads(line) for line in p.read_text().splitlines()]
        for rec in entries:
            if rec["sha256"] != digest(p.parent / rec["name"]):
                raise ValueError("Render hash mismatch: " + str(p))
        unique = len({e["name"] for e in entries})
        renders[str(p.parent.relative_to(ROOT))] = {
            "files": unique,
            "renders": len(entries),
            "seconds": round(sum(e["seconds"] for e in entries), 3),
        }
        if "outputs" in p.parts:
            target = d / "logs" / (p.parent.name + ".jsonl")
            target.write_bytes(p.read_bytes())
    for p in sorted((d / "logs").rglob("h3-*.json")):
        record = read(p)
        if "run_ms" not in record:
            continue
        assert record["state"] == "success"
        dest = d / "outputs" / p.relative_to(d / "logs").with_suffix(".mp4")
        assert digest(dest) == record["sha256"]
        runs.append(
            dict(
                path=str(p.relative_to(ROOT)),
                seed=record["seed"],
                seconds=record["run_ms"] / 1000,
                output_sha256=record["sha256"],
            )
        )
data = dict(renders=renders, h3=runs, assets=inventory)
write(dirs["transfer"] / "logs/media-audit.json", data)
start = "## 港城四阶段 · 2026-12-14"
manifest = ROOT / "assets/manifest.md"
original = manifest.read_text()
body = original.split(start)[0].rstrip() + "\n\n" + start + "\n\n"
body += "[四阶段结果](../research/2026-12-14-harbor-motion/screening.html) · [文件和媒体核验](../research/2026-12-14-harbor-transfer/logs/media-audit.json) · [署名及来源](../research/2026-12-14-harbor-city/README.md)\n\n仅存本地。H3 有原始输出和六秒校时版，不能重复计为模型调用。视频和原生工程不进版本库。\n\n| 本地路径 | 参数 | SHA-256 |\n| --- | --- | --- |\n"
for row in inventory:
    name = row["path"].split(D)[-1].replace("/outputs/", "/")
    desc = f"{row['bytes']:,} B"
    if "frames" in row:
        desc = f"{row['size'][0]} × {row['size'][1]} · {row['frames']} 帧 · {row['seconds']:.3f} 秒"
    elif "audio_seconds" in row:
        desc = f"{row['channels']} 声道 · {row['audio_seconds']:.3f} 秒"
    body += f"| [{name}](../{row['path']}) | {desc} | `{row['sha256']}` |\n"
manifest.write_text(body)
print(
    "Verified",
    len(inventory),
    "files,",
    len(runs),
    "model calls;",
    sum(e["seconds"] for e in runs),
    "seconds.",
)
