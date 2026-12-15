"""Test the encoded wheel in two edits. Search the full circumference, never a predicted sector."""

import json
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d

P = Path(__file__).resolve().parent
O = P / "outputs"
L = P / "logs"
G = json.loads((L / "geometry.json").read_text())
assert len(G) == 481
cv2.setNumThreads(2)
n = 720
rad = np.arange(n) * 2 * np.pi / n
ring = np.stack((np.sin(rad), np.cos(rad)), 1)
radii = np.linspace(0.987, 1.013, 13)
sample = (radii[:, None, None] * ring[None, :, :]).reshape(1, -1, 2).astype(np.float32)


def phase(im, cal):
    # Only centre, perspective and radius are supplied from the camera, not the mark angle.
    src = np.array([[0, 0], [1, 0], [0, 1], [-1, 0], [0, -1]], np.float32)
    H = cv2.findHomography(src, np.array(cal, dtype=np.float32), 0)[0]
    uv = cv2.perspectiveTransform(sample, H).reshape(len(radii), n, 2)
    vals = cv2.remap(im, uv, None, cv2.INTER_LINEAR).astype(float)
    b, g, r = vals.transpose(2, 0, 1)
    # Single amber inspection dab on the dark sidewall. Reject white reflections.
    signal = np.maximum(0, np.minimum(r - b, (g - b) * 2) - 3).mean(axis=0)
    score = gaussian_filter1d(signal, 3.0, mode="wrap")
    k = np.argmax(score)
    offsets = np.arange(-19, 20)
    weights = score[(k + offsets) % n]
    return (k + (offsets @ weights) / max(weights.sum(), 1e-6)) * 2 * np.pi / n, score[
        k
    ]


def test(path, step, partial=False):
    cap = cv2.VideoCapture(str(path))
    rows = []
    prior = None
    duplicates = 0
    while True:
        ok, im = cap.read()
        if not ok:
            break
        idx = len(rows) * step
        row = G[idx]
        a, contrast = phase(im, row["circle"])
        thumb = cv2.resize(im, (172, 86), interpolation=cv2.INTER_AREA)
        if prior is not None and np.array_equal(thumb, prior):
            duplicates += 1
        prior = thumb
        rows.append([idx, a, contrast])
    cap.release()
    if not partial:
        assert len(rows) * step == 480
    assert rows
    phase0 = np.unwrap([r[1] for r in rows])
    observed = np.degrees(phase0)
    gt = np.degrees(np.unwrap([G[i]["check_phase"] for i, a, c in rows]))
    errs = (observed - gt + 180) % 360 - 180
    cons = [r[2] for r in rows]
    diffs = np.diff(observed)
    px0 = np.array([G[i]["x"] for i, a, c in rows])
    distance = (phase0[-1] - phase0[0]) * 0.358
    drift = 100 * abs(distance / (px0[-1] - px0[0]) - 1)
    result = dict(
        frames=len(rows),
        duplicates=duplicates,
        marker_peak_min=min(cons),
        signed_degrees=[min(diffs), max(diffs)],
        reverse_or_still_steps=int(np.count_nonzero(diffs <= 0)),
        mean_abs_error_deg=float(np.mean(np.abs(errs))),
        p95_abs_error_deg=float(np.percentile(np.abs(errs), 95)),
        max_abs_error_deg=float(np.max(np.abs(errs))),
        within_3_degrees=int((abs(errs) < 3).sum()),
        observed_distance_m=float(distance),
        matched_path_m=float(px0[-1] - px0[0]),
        distance_error_percent=float(drift),
    )
    print(path.name, result, flush=True)
    if not partial:
        np.savetxt(
            L / (path.stem + "-phase.csv"),
            np.array(
                [
                    [r[0], ang, target, err, r[2]]
                    for r, ang, target, err in zip(rows, observed, gt, errs)
                ]
            ),
            fmt=["%d", "%.4f", "%.4f", "%.4f", "%.3f"],
            delimiter=",",
            header="source_index,observed_deg,projected_deg,delta_deg,amber_signal",
            comments="",
        )
    if max(abs(errs)) > 3:
        print("Inspect", np.where(abs(errs) > 3)[0][:24])
    return result


def check():
    bounds = np.array([r["bbox"] for r in G])
    margin = np.min(
        np.column_stack(
            (bounds[:, 0], bounds[:, 1], 1920 - bounds[:, 2], 960 - bounds[:, 3])
        )
    )
    report = dict(tire_border_pixels_min=float(margin))
    for k in [
        "normal_load",
        "patch_mm",
        "min_gap_mm",
        "clearance",
        "pitch",
        "z",
        "speed",
    ]:
        values = [r[k] for r in G]
        report[k] = [min(values), max(values)]
    for k in ["casing_phase", "brake_phase", "valve_phase", "check_phase"]:
        a = np.unwrap([r[k] for r in G])
        report[k + "_revolutions"] = float((a[-1] - a[0]) / (2 * np.pi))
        if k == "brake_phase":
            report["max_caliper_deg"] = float(np.degrees(np.ptp(a)))
    travel = np.array([r["x"] - G[0]["x"] for r in G])
    a = np.unwrap([r["casing_phase"] for r in G])
    abs_err = abs((a - a[0]) * 0.358 - travel)
    report["max_distance_error_mm"] = float(1000 * abs_err.max())
    report["rig_distance_m"] = float(travel[-1])
    return report


def main():
    if len(sys.argv) > 1:
        for name, step in [("tracking", 2), ("quarter", 1)]:
            test(Path(sys.argv[1]) / (name + ".mp4"), step, True)
        return
    q = check()
    print(q, flush=True)
    res = {
        "geometry": q,
        "tracking": test(O / "tracking.mp4", 2),
        "quarter": test(O / "quarter.mp4", 1),
    }
    (L / "verification.json").write_text(json.dumps(res, indent=2) + "\n")
    assert (
        q["tire_border_pixels_min"] > 0
        and q["normal_load"][0] > 0
        and q["max_caliper_deg"] < 0.01
    )
    assert (
        q["min_gap_mm"][0] >= -0.1
        and q["min_gap_mm"][1] < 2
        and q["max_distance_error_mm"] < 1
    )
    assert json.loads((L / "caliper.json").read_text())["overlaps"] == {}
    for k in ["tracking", "quarter"]:
        r = res[k]
        assert r["duplicates"] == 0 and r["distance_error_percent"] < 1
        assert r["reverse_or_still_steps"] == 0 and r["within_3_degrees"] == r["frames"]


if __name__ == "__main__":
    main()
