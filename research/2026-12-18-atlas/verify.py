"""Check decoded delivery, event visibility windows and redact local Atlas task evidence."""

import hashlib
import json
import math
import subprocess

import cv2
import numpy as np

from atlas import HERE, RUN
from compare import DIR


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def pose_delta(reference, returned):
    assert all(
        abs(value - returned["intrinsics"][k]) < 1e-4
        for k, value in reference["intrinsics"].items()
    )
    a, b = reference["extrinsics"], returned["extrinsics"]
    assert a["coordinateSystem"] == b["coordinateSystem"] == "rub"
    u, v = np.array(a["quaternion"]), np.array(b["quaternion"])
    cos = abs(np.dot(u, v) / (np.linalg.norm(u) * np.linalg.norm(v)))
    return math.dist(a["position"], b["position"]), math.degrees(
        2 * math.acos(min(1, cos))
    )


def summarize():
    summary = []
    for p in sorted(RUN.glob("*.receipt.json")):
        tag = p.name.split(".")[0]
        rec = json.loads(p.read_text())
        resp = RUN / (tag + ".result.json")
        public = {
            "task": tag,
            "task_id": rec["operation"],
            "estimated_usd": rec["usd_ceiling"],
            "returned": resp.exists(),
        }
        if resp.exists():
            result = json.loads(resp.read_text())
            req = json.loads((RUN / (tag + ".request.json")).read_text())
            public["submit_to_local_receipt_s"] = round(
                resp.stat().st_mtime - p.stat().st_mtime, 1
            )
            if "frames" in result:
                poses = req.get("targetCameras") or [
                    x["camera"] for x in req["targetFrames"]
                ]
                delta = [
                    pose_delta(a, b["camera"])
                    for a, b in zip(poses, result["frames"], strict=True)
                ]
                public.update(
                    frames=len(poses),
                    max_camera_center_error_m=max(d[0] for d in delta),
                    max_rotation_error_deg=max(d[1] for d in delta),
                    prompt_unchanged=req["prompt"] == result.get("promptUsed"),
                )
                assert (
                    public["max_camera_center_error_m"] < 0.005
                    and public["max_rotation_error_deg"] < 0.005
                )
        summary.append(public)
    (HERE / "operations.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def audio(path):
    return (
        subprocess.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                str(path),
                "-map",
                "0:a",
                "-c",
                "copy",
                "-f",
                "hash",
                "-hash",
                "sha256",
                "-",
            ]
        )
        .decode()
        .strip()
    )


def probe(path):
    streams = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", path]
        )
    )["streams"]
    v = streams[0]
    assert (
        v["r_frame_rate"] == "24/1"
        and int(v["nb_frames"]) == 96
        and float(v["duration"]) == 4
    )
    assert all(abs(float(t["duration"]) - 4) < 0.01 for t in streams)
    cap = cv2.VideoCapture(str(path))
    prev = None
    count = 0
    while True:
        ok, data = cap.read()
        if not ok:
            break
        small = cv2.resize(data, (160, 72), interpolation=cv2.INTER_AREA)
        if prev is not None:
            assert not np.array_equal(small, prev), (path, count)
        prev = small
        count += 1
    cap.release()
    assert count == 96
    has_audio = len(streams) == 2
    if has_audio and path.name != "low.mp4":
        assert audio(path) == audio(DIR / "base.mp4")
    return {
        "file": path.name,
        "sha256": digest(path),
        "width": v["width"],
        "height": v["height"],
        "decoded_frames": count,
        "seconds": float(v["duration"]),
        "audio": has_audio,
    }


if __name__ == "__main__":
    print(summarize())
    videos = [probe(p) for p in sorted(DIR.glob("*.mp4"))]
    (HERE / "delivery.json").write_text(json.dumps(videos, indent=2) + "\n")
    print("Checked", len(videos), "videos")
