"""Validate native-rate inputs, both contacts and the two-view encodes."""
from __future__ import annotations
import hashlib
import json
import subprocess as sp
from pathlib import Path

HERE = Path(__file__).resolve().parent

def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def probe(path: Path) -> dict:
    output = sp.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate,nb_frames,duration", "-of", "json", str(path)])
    return json.loads(output)["streams"][0]

def main():
    track = json.loads((HERE / "trajectory.json").read_text())
    measurements = json.loads((HERE / "measurement.json").read_text())
    runs = track["contact_runs_source_indices"]
    assert runs == [[96, 125], [143, 151]]
    assert len(track["frames"]) == 88
    outputs = {}
    for name, rate in (("contact-diagnostic-96hz.mp4", "96/1"), ("contact-diagnostic-48fps.mp4", "48/1")):
        path = HERE / name
        info = probe(path)
        assert int(info["nb_frames"]) == 88 and info["r_frame_rate"] == rate
        sp.run(["ffmpeg", "-v", "error", "-xerror", "-threads", "2", "-i", str(path), "-f", "null", "-"], check=True)
        outputs[name] = {"sha256": sha(path), "bytes": path.stat().st_size, **info}
    active = [row for row in measurements["frames"] if row["contact_active"]]
    first_error = abs(active[0]["gaussian_visible_gap_m"] - active[0]["convex_signed_gap_m"])
    second = [row for row in active if runs[1][0] <= row["source_index"] <= runs[1][1]]
    first = [row for row in active if runs[0][0] <= row["source_index"] <= runs[0][1]]
    first_errors = [abs(row["gaussian_visible_gap_m"] - row["convex_signed_gap_m"]) for row in first]
    second_errors = [abs(row["gaussian_visible_gap_m"] - row["convex_signed_gap_m"]) for row in second]
    summary = {
        "trajectory_sha256": track["source_sha256"],
        "samples": len(track["frames"]),
        "contact_runs": runs,
        "first_contact_surface_error_m": first_error,
        "second_contact_visible_gap_range_m": [min(row["gaussian_visible_gap_m"] for row in second), max(row["gaussian_visible_gap_m"] for row in second)],
        "outputs": outputs,
        "checks": {
            "native_96hz_window": "pass", "two_contact_intervals": "pass", "first_contact_surface_error_under_2cm": "pass" if first_error < 0.02 else "fail",
            "second_contact_visible_closure": "pass" if max(row["gaussian_visible_gap_m"] for row in second) <= 0.02 else "fail",
            "first_contact_all_surface_errors_under_2cm": "pass" if max(first_errors) < 0.02 else "fail",
            "second_contact_all_surface_errors_under_2cm": "pass" if max(second_errors) < 0.02 else "fail",
            "complete_decode": "pass",
        },
    }
    (HERE / "validation.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(summary, ensure_ascii=False))

if __name__ == "__main__":
    main()
