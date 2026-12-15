"""Estimate independent screen-space motion from endpoint masks using sparse optical flow."""

import argparse
import itertools
import json
from pathlib import Path

import cv2
import numpy as np


def walk(images, mask, n):
    # Seed each vehicle separately. Do not use middle-frame projections.
    groups = []
    original = []
    widths = []
    for i in range(n):
        m = np.uint8(mask == i + 1) * 255
        x, y, w, h = cv2.boundingRect(m)
        p = cv2.goodFeaturesToTrack(images[0], 60, 0.006, 3, mask=m, blockSize=5)
        if p is None or len(p) < 3:
            raise ValueError(i)
        groups.append(p.reshape(-1, 2))
        original.append([x + w / 2, y + h / 2])
        widths.append(w)
    pos = np.array(original)
    hist = [pos.copy()]
    supports = []
    lk = {
        "winSize": (17, 17),
        "maxLevel": 2,
        "criteria": (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 15, 0.01),
    }
    for before, after in itertools.pairwise(images):
        seeds = np.vstack(groups)
        updated, ok, _ = cv2.calcOpticalFlowPyrLK(before, after, seeds, None, **lk)
        reverse, rok, _ = cv2.calcOpticalFlowPyrLK(after, before, updated, None, **lk)
        valid = (
            (ok.ravel() > 0)
            & (rok.ravel() > 0)
            & (np.linalg.norm(reverse - seeds, axis=1) < 1.4)
        )
        idx = 0
        available = []
        for j, g in enumerate(groups):
            step = updated[idx : idx + len(g)] - g
            good = valid[idx : idx + len(g)] & (np.linalg.norm(step, axis=1) < 15)
            vel = np.median(step[good], axis=0) if good.any() else np.zeros(2)
            good &= np.linalg.norm(step - vel, axis=1) < 1.75
            vel = np.median(step[good], axis=0) if good.any() else np.zeros(2)
            pos[j] += vel
            groups[j] = np.where(
                good[:, None], updated[idx : idx + len(g)], g + vel
            ).astype(np.float32)
            idx += len(g)
            available.append(int(good.sum()))
        hist.append(pos.copy())
        supports.append(available)
    return np.array(hist), np.array(supports), np.array(widths)


def main():
    cv2.setNumThreads(3)
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("count", type=int)
    p.add_argument("--source", action="store_true")
    a = p.parse_args()
    d = a.folder
    n = a.count
    prefix = f"high-{n}"
    stem = prefix if a.source else f"cars-{n}"
    v = d / "outputs" / (stem + (".mp4" if a.source else "-6s.mp4"))
    reader = cv2.VideoCapture(str(v))
    images = []
    while True:
        ok, im = reader.read()
        if not ok:
            break
        images.append(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY))
    reader.release()
    if len(images) != 144:
        raise ValueError(v)
    masks = [
        cv2.imread(str(d / "outputs" / prefix / "id" / f"{i:03d}.png"), 0)
        for i in (0, 143)
    ]
    f, sa, width = walk(images, masks[0], n)
    r, sb, width2 = walk(images[::-1], masks[1], n)
    r = r[::-1]
    separation = np.linalg.norm(f - r, axis=2)
    good = separation < 0.35 * np.minimum(width, width2)[None, :]
    good[1:] &= sa >= 3
    good[:-1] &= sb[::-1] >= 3
    mean = (f + r) * 0.5
    for i in range(144):
        dist = (
            np.linalg.norm(mean[i, :, None] - mean[i, None, :], axis=-1)
            + np.eye(n) * 1e5
        )
        good[i] &= np.min(dist, axis=1) > 0.5 * np.minimum(width, width2)
    truth = json.loads((d / "logs" / f"{prefix}-render.json").read_text())["rows"]
    gt = np.array(
        [
            [[x + w / 2, y + h / 2] for _, x, y, w, h, _ in row["objects"]]
            for row in truth
        ]
    )
    err = np.linalg.norm(mean - gt, axis=2)
    gap = mean[:, 0, 1] - mean[:, 1, 1]
    gtgap = gt[:, 0, 1] - gt[:, 1, 1]
    # Calibrate the unequal roof heights at the known frame of equal station.
    cross = [
        i
        for i in range(len(gap) - 4)
        if np.all(gap[i : i + 5] >= gtgap[72]) and good[i : i + 5, :2].all()
    ]
    info = {
        "matched": int(good.sum()),
        "total": n * 144,
        "complete_frames": int(good.all(axis=1).sum()),
        "per_car": good.sum(axis=0).tolist(),
        "median_err_if_matched": round(float(np.median(err[good])), 2)
        if good.any()
        else None,
        "median_discrepancy_px": round(float(np.median(separation)), 2),
        "gap_change_frame": cross[0] if cross else None,
        "gap_midpoint_px": round(float(gap[72]), 2),
        "expected_gap_midpoint_px": float(gtgap[72]),
    }
    print(stem, info, flush=True)
    rec = {
        "summary": info,
        "forward": f.round(2).tolist(),
        "reverse": r.round(2).tolist(),
        "valid": good.astype(int).tolist(),
        "support_f": sa.tolist(),
        "support_r": sb[::-1].tolist(),
    }
    (d / "logs" / f"{stem}-flow.json").write_text(
        json.dumps(rec, separators=(",", ":")) + "\n"
    )


if __name__ == "__main__":
    main()
