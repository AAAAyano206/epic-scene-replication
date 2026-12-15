"""Prepare, preflight, submit, and collect two conditioned Harbor City H3 takes.

The default actions are local and read-only.  A generation request requires an
explicit command-line acknowledgement, a separate environment gate, a recent
successful remote preflight, and a source manifest made from an attested
original Blender render.  The script never retries a submission automatically.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import tempfile
import time
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CASE = os.environ.get("HARBOR_H3_CASE", "").strip()
CASE_LAYOUTS = {
    "": ("2026-12-14-harbor-motion", ""),
    "edit": ("2026-12-14-harbor-motion", "edit-h3"),
    "market": ("2026-12-14-harbor-transfer", "market-h3"),
}
if CASE not in CASE_LAYOUTS:
    raise ValueError("HARBOR_H3_CASE must be unset, 'edit', or 'market'")
EXPERIMENT_NAME, CASE_SUBDIRECTORY = CASE_LAYOUTS[CASE]
EXPERIMENT = ROOT / "research" / EXPERIMENT_NAME
LOGS = EXPERIMENT / "logs" / CASE_SUBDIRECTORY
OUTPUTS = EXPERIMENT / "outputs" / CASE_SUBDIRECTORY
PROMPTS = EXPERIMENT / "prompts" / CASE_SUBDIRECTORY
REMOTE_HELPER = HERE / "h3_remote.py"
MODES = ("anchors", "reference")
EXISTING_MODELARTS = (
    ROOT.parent / "video-ad-research/h3-live-studio/engine/modelarts.py"
)
SOURCE_SIZES = {(1344, 768), (1280, 720), (1152, 648), (960, 540)}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def json_write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    temporary.replace(path)


def run_json(command: list[str]) -> dict:
    return json.loads(subprocess.check_output(command, text=True, timeout=120))


def media_probe(path: Path, *, count_frames: bool = False) -> dict:
    if not path.is_file():
        raise FileNotFoundError(path)
    command = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
    ]
    if count_frames:
        command.append("-count_frames")
    command += [
        "-show_entries",
        "stream=codec_name,width,height,avg_frame_rate,r_frame_rate,nb_frames,nb_read_frames,pix_fmt:format=duration,size",
        "-of",
        "json",
        str(path),
    ]
    value = run_json(command)
    if len(value.get("streams", [])) != 1:
        raise ValueError(f"Expected one video stream in {path}")
    stream = value["streams"][0]
    frame_rate = float(Fraction(stream["avg_frame_rate"]))
    frame_count = stream.get("nb_read_frames") or stream.get("nb_frames")
    return {
        "codec": stream.get("codec_name"),
        "width": int(stream["width"]),
        "height": int(stream["height"]),
        "fps": frame_rate,
        "frames": int(frame_count) if frame_count and frame_count != "N/A" else None,
        "duration": float(value["format"]["duration"]),
        "bytes": int(value["format"]["size"]),
        "pixel_format": stream.get("pix_fmt"),
    }


def delivery_probe(path: Path) -> dict:
    """Return the delivery-relevant video and audio stream properties."""
    value = run_json(
        [
            "ffprobe",
            "-v",
            "error",
            "-count_frames",
            "-show_entries",
            (
                "stream=index,codec_type,codec_name,width,height,avg_frame_rate,"
                "nb_frames,nb_read_frames,duration,sample_rate,channels:format=duration,size"
            ),
            "-of",
            "json",
            str(path),
        ]
    )
    videos = [row for row in value.get("streams", []) if row.get("codec_type") == "video"]
    audios = [row for row in value.get("streams", []) if row.get("codec_type") == "audio"]
    if len(videos) != 1 or len(audios) != 1:
        raise ValueError(f"Expected one video and one audio stream in {path}")
    video = videos[0]
    audio = audios[0]
    frames = video.get("nb_read_frames") or video.get("nb_frames")
    return {
        "video": {
            "codec": video.get("codec_name"),
            "width": int(video["width"]),
            "height": int(video["height"]),
            "fps": float(Fraction(video["avg_frame_rate"])),
            "frames": int(frames),
            "duration": float(video["duration"]),
        },
        "audio": {
            "codec": audio.get("codec_name"),
            "sample_rate": int(audio["sample_rate"]),
            "channels": int(audio["channels"]),
            "duration": float(audio["duration"]),
        },
        "duration": float(value["format"]["duration"]),
        "bytes": int(value["format"]["size"]),
    }


def validate_source_video(path: Path) -> dict:
    info = media_probe(path, count_frames=True)
    failures = []
    if (info["width"], info["height"]) not in SOURCE_SIZES:
        failures.append(
            "source must be 1344 x 768, 1280 x 720, 1152 x 648, or 960 x 540"
        )
    if abs(info["fps"] - 24.0) > 0.001:
        failures.append("source must be 24 fps")
    if info["frames"] != 144:
        failures.append("source must contain exactly 144 decoded frames")
    if not 5.95 <= info["duration"] <= 6.05:
        failures.append("source duration must be 6 seconds")
    if failures:
        raise ValueError("; ".join(failures))
    return info


def validate_conditioning_video(path: Path) -> dict:
    info = media_probe(path, count_frames=True)
    failures = []
    if (info["width"], info["height"]) != (1344, 768):
        failures.append("conditioning video must be 1344 x 768")
    if abs(info["fps"] - 24.0) > 0.001 or info["frames"] != 144:
        failures.append("conditioning video must contain 144 frames at 24 fps")
    if not 5.95 <= info["duration"] <= 6.05:
        failures.append("conditioning video duration must be 6 seconds")
    if info["bytes"] > 64 * 1024 * 1024:
        failures.append("conditioning video exceeds the 64 MiB deployment limit")
    if failures:
        raise ValueError("; ".join(failures))
    return info


def validate_png(path: Path) -> dict:
    data = path.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n") or len(data) > 8 * 1024 * 1024:
        raise ValueError(f"Invalid or oversized PNG: {path}")
    value = run_json(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "json",
            str(path),
        ]
    )
    stream = value["streams"][0]
    if (int(stream["width"]), int(stream["height"])) != (1344, 768):
        raise ValueError(f"Anchor must be 1344 x 768: {path}")
    return {"bytes": len(data), "sha256": digest(data), "width": 1344, "height": 768}


def prompt_path(mode: str) -> Path:
    return PROMPTS / f"h3-{mode}.txt"


def output_frame(which: str) -> Path:
    return OUTPUTS / f"h3-{which}-frame.png"


def conditioning_video() -> Path:
    return OUTPUTS / "h3-conditioning.mp4"


def input_manifest_path() -> Path:
    return LOGS / "h3-input.json"


def prepare(source: Path, seed: int, attested: bool) -> None:
    if not attested:
        raise ValueError("Pass --original-blender-render after verifying source provenance")
    source = source.resolve()
    info = validate_source_video(source)
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    anchors = (output_frame("first"), output_frame("last"))
    with tempfile.TemporaryDirectory(dir=OUTPUTS) as temporary:
        temporary_path = Path(temporary)
        normalized = temporary_path / "conditioning.mp4"
        first = temporary_path / "first.png"
        last = temporary_path / "last.png"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                str(source),
                "-vf",
                "scale=1344:768:force_original_aspect_ratio=decrease,pad=1344:768:(ow-iw)/2:(oh-ih)/2:black,setsar=1",
                "-frames:v",
                "144",
                "-an",
                "-c:v",
                "libx264",
                "-crf",
                "10",
                "-preset",
                "slow",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(normalized),
            ],
            check=True,
            timeout=180,
        )
        validate_conditioning_video(normalized)
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                str(normalized),
                "-vf",
                "select=eq(n\\,0)",
                "-frames:v",
                "1",
                "-update",
                "1",
                str(first),
            ],
            check=True,
            timeout=120,
        )
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                str(normalized),
                "-vf",
                "select=eq(n\\,143)",
                "-frames:v",
                "1",
                "-update",
                "1",
                str(last),
            ],
            check=True,
            timeout=120,
        )
        validate_png(first)
        validate_png(last)
        normalized.replace(conditioning_video())
        first.replace(anchors[0])
        last.replace(anchors[1])
    record = {
        "source": str(source),
        "source_sha256": file_digest(source),
        "source_role": "original_blender_direct_render",
        "attested_original": True,
        "media": info,
        "conditioning": {
            "path": str(conditioning_video()),
            "sha256": file_digest(conditioning_video()),
            "media": validate_conditioning_video(conditioning_video()),
            "normalization": (
                "preserve aspect ratio; pad to 1344 x 768 with black bars; "
                "H.264 CRF 10; no audio"
            ),
        },
        "seed": seed,
        "anchors": {
            "first": {"path": str(anchors[0]), **validate_png(anchors[0])},
            "last": {"path": str(anchors[1]), **validate_png(anchors[1])},
        },
        "prompts": {
            mode: {
                "path": str(prompt_path(mode)),
                "sha256": file_digest(prompt_path(mode)),
            }
            for mode in MODES
        },
        "prepared_ms": int(time.time() * 1000),
        "new_jobs": 0,
    }
    json_write(input_manifest_path(), record)
    print(json.dumps(record, ensure_ascii=False, indent=2))


def load_and_verify_input() -> dict:
    record = json.loads(input_manifest_path().read_text())
    source = Path(record["source"])
    if not record.get("attested_original") or record.get("source_role") != "original_blender_direct_render":
        raise ValueError("Input is not attested as an original Blender direct render")
    current = validate_source_video(source)
    if current != record["media"] or file_digest(source) != record["source_sha256"]:
        raise ValueError("Source video changed after preparation")
    conditioned = Path(record["conditioning"]["path"])
    current_conditioning = validate_conditioning_video(conditioned)
    if (
        current_conditioning != record["conditioning"]["media"]
        or file_digest(conditioned) != record["conditioning"]["sha256"]
    ):
        raise ValueError("Conditioning video changed after preparation")
    for name in ("first", "last"):
        item = record["anchors"][name]
        path = Path(item["path"])
        observed = validate_png(path)
        if observed != {key: item[key] for key in observed}:
            raise ValueError(f"{name} anchor changed after preparation")
    for mode in MODES:
        item = record["prompts"][mode]
        path = Path(item["path"])
        if path != prompt_path(mode) or file_digest(path) != item["sha256"]:
            raise ValueError(f"{mode} prompt changed after preparation")
    return record


def existing_ssh_argv() -> list[str] | None:
    if not EXISTING_MODELARTS.is_file():
        return None
    import importlib.util

    specification = importlib.util.spec_from_file_location(
        "harbor_existing_modelarts", EXISTING_MODELARTS
    )
    if not specification or not specification.loader:
        return None
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    command = list(module.ssh_argv())
    return [*command[:-1], "-o", "StrictHostKeyChecking=yes", command[-1]]


def ssh_base() -> list[str] | None:
    if "H3_MODELARTS_HOST" not in os.environ:
        return existing_ssh_argv()
    host = os.environ["H3_MODELARTS_HOST"]
    if host.startswith("-") or any(character.isspace() for character in host):
        raise ValueError("Invalid SSH destination")
    command = [
        "ssh",
        "-T",
        "-o",
        "BatchMode=yes",
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        "ConnectTimeout=10",
    ]
    key = os.environ.get("H3_MODELARTS_KEY")
    if key:
        path = Path(key).expanduser()
        if not path.is_file():
            raise FileNotFoundError("H3_MODELARTS_KEY does not point to a file")
        command += ["-o", "IdentitiesOnly=yes", "-i", str(path)]
    if "H3_MODELARTS_PORT" in os.environ:
        command += ["-p", str(int(os.environ["H3_MODELARTS_PORT"]))]
    return [*command, host]


def ssh_command(action: str, *arguments: object, payload: str | None = None) -> tuple[list[str], bytes]:
    base = ssh_base()
    if not base:
        raise RuntimeError("No existing authorized ModelArts SSH route is available")
    command = [
        *base,
        "cd ~/work/minimax-h3-deployment && venv/bin/python -B - "
        + shlex.join([action, *map(str, arguments)]),
    ]
    source = REMOTE_HELPER.read_text()
    if payload is not None:
        source = "import io,sys;sys.stdin=io.StringIO(" + repr(payload) + ")\n" + source
    return command, source.encode()


def remote_preflight() -> dict:
    if ssh_base() is None:
        value = {
            "ready": False,
            "configured": False,
            "blocker": "No existing authorized ModelArts SSH route is available",
            "local_checked_ms": int(time.time() * 1000),
            "new_jobs": 0,
        }
    else:
        command, source = ssh_command("preflight")
        completed = subprocess.run(
            command,
            input=source,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=90,
        )
        if completed.returncode:
            value = {
                "ready": False,
                "configured": True,
                "blocker": completed.stderr.decode(errors="replace")[:500],
                "local_checked_ms": int(time.time() * 1000),
                "new_jobs": 0,
            }
        else:
            value = json.loads(completed.stdout)
            value["configured"] = True
            value["local_checked_ms"] = int(time.time() * 1000)
    json_write(LOGS / "h3-remote-preflight.json", value)
    return value


def local_preflight(run_remote: bool) -> dict:
    failures = []
    try:
        record = load_and_verify_input()
    except Exception as error:
        record = None
        failures.append(type(error).__name__ + ": " + str(error))
    dry_modes = {}
    if record:
        for mode in MODES:
            if mode == "anchors":
                sources = [Path(record["anchors"][name]["path"]) for name in ("first", "last")]
            else:
                sources = [Path(record["conditioning"]["path"])]
            dry_modes[mode] = {
                "model": "MiniMax-H3",
                "mode": "FL2VA first+last" if mode == "anchors" else "REF2VA reference video",
                "duration": 6,
                "width": 1344,
                "height": 768,
                "fps": 24,
                "steps": 4,
                "seed": record["seed"],
                "prompt_sha256": file_digest(prompt_path(mode)),
                "assets": [
                    {"name": path.name, "sha256": file_digest(path), "bytes": path.stat().st_size}
                    for path in sources
                ],
                "estimated_request_asset_bytes_base64": sum(
                    4 * ((path.stat().st_size + 2) // 3) for path in sources
                ),
            }
    remote = remote_preflight() if run_remote else {
        "checked": False,
        "ready": False,
        "blocker": "Remote read-only preflight was skipped",
        "new_jobs": 0,
    }
    result = {
        "local_ready": not failures,
        "failures": failures,
        "modes": dry_modes,
        "remote": remote,
        "new_jobs": 0,
        "checked_ms": int(time.time() * 1000),
    }
    json_write(LOGS / "h3-dry-run.json", result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


def encoded(path: Path) -> dict:
    data = path.read_bytes()
    return {
        "name": path.name,
        "sha256": digest(data),
        "base64": base64.b64encode(data).decode("ascii"),
    }


def submission_paths(mode: str) -> tuple[Path, Path, Path]:
    return (
        LOGS / f"h3-{mode}.jsonl",
        LOGS / f"h3-{mode}.json",
        OUTPUTS / f"h3-{mode}.mp4",
    )


def require_submit_gate(approved: bool) -> None:
    if not approved or os.environ.get("HARBOR_H3_SUBMIT_APPROVED") != "1":
        raise PermissionError(
            "Submission is locked. Explicitly pass --approved and set "
            "HARBOR_H3_SUBMIT_APPROVED=1 after the coordinator approves the final input."
        )


def submit(mode: str, approved: bool, seed: int | None) -> None:
    require_submit_gate(approved)
    record = load_and_verify_input()
    seed = record["seed"] if seed is None else seed
    remote_record = json.loads((LOGS / "h3-remote-preflight.json").read_text())
    age = int(time.time() * 1000) - remote_record["local_checked_ms"]
    if not remote_record.get("ready") or age > 15 * 60 * 1000:
        raise RuntimeError("A successful remote preflight from the last 15 minutes is required")
    log, receipt, output = submission_paths(mode)
    if log.exists() or receipt.exists() or output.exists():
        raise FileExistsError("This mode already has a local request record; inspect it before retrying")
    if mode == "anchors":
        assets = [encoded(output_frame("first")), encoded(output_frame("last"))]
    else:
        assets = [encoded(Path(record["conditioning"]["path"]))]
    payload = json.dumps(
        {
            "mode": mode,
            "text": prompt_path(mode).read_text().strip(),
            "seed": seed,
            "assets": assets,
        },
        ensure_ascii=False,
    )
    command, source = ssh_command("submit", payload=payload)
    completed = subprocess.run(
        command,
        input=source,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=180,
    )
    if completed.stdout:
        log.write_bytes(completed.stdout)
    if completed.returncode:
        error = LOGS / f"h3-{mode}-submit-error.txt"
        error.write_text(completed.stderr.decode(errors="replace")[:2000])
        raise RuntimeError(
            f"Remote submit did not complete. Inspect {log if log.exists() else error}; do not retry blindly."
        )
    lines = completed.stdout.decode().splitlines()
    if len(lines) != 2:
        raise RuntimeError("Submission receipt is incomplete; inspect the original task before retrying")
    intent, job = map(json.loads, lines)
    if job["mode"] != mode or job["seed"] != seed:
        raise RuntimeError("Submission receipt does not match the local request")
    if intent["intent"]["source_assets"] != job["source_assets"]:
        raise RuntimeError("Remote source asset receipt mismatch")
    print(mode, job["prompt_id"])


def collect(mode: str) -> str:
    log, receipt, output = submission_paths(mode)
    lines = log.read_text().splitlines()
    if len(lines) != 2:
        raise RuntimeError("Missing task ID; inspect the submission record before trying again")
    intent, job = map(json.loads, lines)
    if job["prompt_sha256"] != digest(intent["spec"]["prompt"].encode()):
        raise ValueError("Prompt hash mismatch in saved submission")
    if receipt.exists() and output.exists():
        saved = json.loads(receipt.read_text())
        if file_digest(output) == saved["sha256"]:
            return "success"
    command, source = ssh_command(
        "collect", job["port"], job["prompt_id"], job["filename_prefix"]
    )
    raw = subprocess.check_output(command, input=source, timeout=120)
    head, separator, media = raw.partition(b"\n")
    if not separator:
        raise RuntimeError("Remote collection did not return a receipt")
    meta = json.loads(head)
    state = meta["state"]
    if state == "error":
        receipt.write_bytes(head + b"\n")
        raise RuntimeError("H3 execution failed; see the saved receipt")
    if state != "success":
        print(mode, state)
        return state
    if (
        not media
        or len(media) != meta["bytes"]
        or digest(media) != meta["sha256"]
        or any(job[key] != meta[key] for key in ("prompt_id", "seed", "prompt_sha256"))
    ):
        raise RuntimeError("Returned media or task receipt does not match the request")
    if output.exists() and output.read_bytes() != media:
        raise FileExistsError("A different local MP4 already exists")
    output.write_bytes(media)
    json_write(receipt, meta)
    print(mode, "success", meta["run_ms"])
    return state


def watch(mode: str, attempts: int) -> None:
    for index in range(attempts):
        state = collect(mode)
        if state == "success":
            return
        if index + 1 < attempts:
            time.sleep(16)
    raise TimeoutError("The existing task is not complete; continue collecting its saved task ID")


def normalized_output(mode: str) -> Path:
    return OUTPUTS / f"h3-{mode}-6s.mp4"


def validate_delivery(path: Path) -> dict:
    info = delivery_probe(path)
    video = info["video"]
    failures = []
    if (video["width"], video["height"]) != (1344, 768):
        failures.append("delivery must be 1344 x 768")
    if abs(video["fps"] - 24.0) > 0.001 or video["frames"] != 144:
        failures.append("delivery must contain exactly 144 frames at 24 fps")
    if not 5.95 <= video["duration"] <= 6.05 or not 5.95 <= info["duration"] <= 6.05:
        failures.append("delivery duration must be 6 seconds")
    if not 5.90 <= info["audio"]["duration"] <= 6.05:
        failures.append("delivery audio must cover the 6-second timeline")
    if failures:
        raise ValueError("; ".join(failures))
    return info


def normalize(mode: str) -> dict:
    """Conform a collected H3 take to the project's 144-frame delivery clock."""
    _, receipt_path, source = submission_paths(mode)
    destination = normalized_output(mode)
    record_path = LOGS / f"h3-{mode}-6s.json"
    if not source.is_file() or not receipt_path.is_file():
        raise FileNotFoundError(f"Collect the successful {mode} task before normalizing")
    receipt = json.loads(receipt_path.read_text())
    source_hash = file_digest(source)
    if receipt.get("state") != "success" or source_hash != receipt.get("sha256"):
        raise ValueError("Remote output does not match its successful receipt")
    source_info = delivery_probe(source)
    source_video = source_info["video"]
    if (
        (source_video["width"], source_video["height"]) != (1344, 768)
        or abs(source_video["fps"] - 24.0) > 0.001
        or source_video["frames"] not in (144, 158)
    ):
        raise ValueError(f"Unexpected native H3 frame grid: {source_video}")
    if destination.exists():
        if record_path.exists():
            saved = json.loads(record_path.read_text())
            if (
                saved.get("input_sha256") == source_hash
                and saved.get("sha256") == file_digest(destination)
            ):
                validate_delivery(destination)
                return saved
        raise FileExistsError(f"A different normalized output already exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source_video["frames"] == 144:
        command = ["copy", str(source), str(destination)]
        method = "native 144-frame take copied without transcoding"
        shutil.copyfile(source, destination)
    else:
        if mode == "anchors":
            video_filter = (
                "select='gt(floor(n*143/157),floor((n-1)*143/157))',"
                "setpts=N/(24*TB)"
            )
            audio_filter = "atempo=1.09722222222,apad,atrim=duration=6,asetpts=PTS-STARTPTS"
            method = "uniformly selected 144 of 158 frames including both endpoints"
        else:
            video_filter = "select='lt(n,144)',setpts=N/(24*TB)"
            audio_filter = "atrim=duration=6,asetpts=PTS-STARTPTS"
            method = "selected the first 144 of 158 frames"
        temporary = destination.with_name(destination.stem + ".tmp.mp4")
        if temporary.exists():
            temporary.unlink()
        command = [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-y",
            "-i",
            str(source),
            "-vf",
            video_filter,
            "-af",
            audio_filter,
            "-c:v",
            "libx264",
            "-crf",
            "15",
            "-preset",
            "fast",
            "-threads",
            "3",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            str(temporary),
        ]
        try:
            subprocess.run(command, check=True, timeout=300)
            validate_delivery(temporary)
            temporary.replace(destination)
        finally:
            if temporary.exists():
                temporary.unlink()
    delivery = validate_delivery(destination)
    result = {
        "case": CASE or "default",
        "mode": mode,
        "input": str(source),
        "input_sha256": source_hash,
        "input_media": source_info,
        "output": str(destination),
        "sha256": file_digest(destination),
        "media": delivery,
        "method": method,
        "command": command,
        "ffmpeg": subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[0],
        "normalized_ms": int(time.time() * 1000),
    }
    json_write(record_path, result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


def status() -> None:
    value = {"case": CASE or "default", "paths": {
        "logs": str(LOGS), "outputs": str(OUTPUTS), "prompts": str(PROMPTS)
    }}
    for mode in MODES:
        log, receipt, output = submission_paths(mode)
        value[mode] = {
            "submitted": log.exists() and len(log.read_text().splitlines()) == 2,
            "receipt": receipt.exists(),
            "output": output.exists(),
            "output_sha256": file_digest(output) if output.exists() else None,
            "normalized_output": normalized_output(mode).exists(),
            "normalized_sha256": (
                file_digest(normalized_output(mode)) if normalized_output(mode).exists() else None
            ),
        }
    print(json.dumps(value, ensure_ascii=False, indent=2))


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    commands = result.add_subparsers(dest="action", required=True)
    prepare_parser = commands.add_parser("prepare", help="validate an original 6-second render")
    prepare_parser.add_argument("source", type=Path)
    prepare_parser.add_argument("--seed", type=int, default=26121407)
    prepare_parser.add_argument("--original-blender-render", action="store_true")
    preflight_parser = commands.add_parser("preflight", help="perform no-cost local and remote checks")
    preflight_parser.add_argument("--skip-remote", action="store_true")
    submit_parser = commands.add_parser("submit", help="create exactly one approved H3 request")
    submit_parser.add_argument("mode", choices=MODES)
    submit_parser.add_argument("--seed", type=int)
    submit_parser.add_argument("--approved", action="store_true")
    collect_parser = commands.add_parser("collect", help="query and collect one saved request")
    collect_parser.add_argument("mode", choices=MODES)
    watch_parser = commands.add_parser("watch", help="wait for one saved request")
    watch_parser.add_argument("mode", choices=MODES)
    watch_parser.add_argument("--attempts", type=int, default=38)
    normalize_parser = commands.add_parser(
        "normalize", help="conform collected output to 144 frames and 6 seconds"
    )
    normalize_parser.add_argument("mode", choices=(*MODES, "all"))
    commands.add_parser("status", help="show local request and output state")
    return result


def main() -> None:
    args = parser().parse_args()
    LOGS.mkdir(parents=True, exist_ok=True)
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    if args.action == "prepare":
        prepare(args.source, args.seed, args.original_blender_render)
    elif args.action == "preflight":
        local_preflight(not args.skip_remote)
    elif args.action == "submit":
        submit(args.mode, args.approved, args.seed)
    elif args.action == "collect":
        collect(args.mode)
    elif args.action == "watch":
        watch(args.mode, args.attempts)
    elif args.action == "normalize":
        for mode in MODES if args.mode == "all" else (args.mode,):
            normalize(mode)
    else:
        status()


if __name__ == "__main__":
    try:
        main()
    except (FileNotFoundError, ValueError, PermissionError, RuntimeError) as error:
        raise SystemExit(str(error)) from error
