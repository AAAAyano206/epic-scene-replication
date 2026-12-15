"""Check appearance continuity between known endpoints without using intermediate GT for tracking."""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from layout import H, W


def follow(frames, objects):
    results = []
    for j, x, y, w, h, _ in objects:
        cx = x + w / 2
        cy = y + h / 2
        # Full-color local context includes a thin ring of road around the car.
        x0 = max(x - 3, 0)
        x1 = min(x + w + 3, W)
        y0 = max(y - 3, 0)
        y1 = min(y + h + 3, H)
        template = frames[0][y0:y1, x0:x1]
        width = x1 - x0
        height = y1 - y0
        track = []
        for img in frames:
            left = max(0, round(cx - width / 2) - 10)
            top = max(0, round(cy - height / 2) - 10)
            roi = img[top : min(H, top + height + 21), left : min(W, left + width + 21)]
            if roi.shape[0] < height or roi.shape[1] < width:
                track.append((cx, cy, -1))
                continue
            r = cv2.matchTemplate(roi, template, cv2.TM_CCOEFF_NORMED)
            _, score, _, (u, v) = cv2.minMaxLoc(r)
            if score > 0.25:
                cx = left + u + width / 2
                cy = top + v + height / 2
            track.append((cx, cy, round(score, 4)))
        results.append(track)
    return np.array(results)


def main():
    cv2.setNumThreads(2)
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("count", type=int)
    p.add_argument("--source", action="store_true")
    a = p.parse_args()
    d = a.folder
    n = a.count
    ref = json.loads((d / "logs" / f"high-{n}-render.json").read_text())["rows"]
    stem = ("high-" if a.source else "cars-") + str(n)
    movie = d / "outputs" / (stem + (".mp4" if a.source else "-6s.mp4"))
    cap = cv2.VideoCapture(str(movie))
    images = []
    while True:
        ok, im = cap.read()
        if not ok:
            break
        images.append(im)
    cap.release()
    if len(images) != 144:
        raise ValueError("Wrong number of frames")
    first = ref[0]["objects"]
    last = ref[-1]["objects"]
    fwd = follow(images, first)
    rev = follow(images[::-1], last)[:, ::-1]
    centers = (fwd[:, :, :2] + rev[:, :, :2]) * 0.5
    agreement = np.linalg.norm(fwd[:, :, :2] - rev[:, :, :2], axis=2)
    widths = np.array([min(u[3], v[3]) for u, v in zip(first, last)])[:, None]
    scores = np.minimum(fwd[:, :, 2], rev[:, :, 2])
    hits = (scores >= 0.55) & (agreement <= 0.35 * widths)
    # Two endpoints cannot claim the same feature at the same time.
    for i in range(144):
        delta = centers[:, i, None, :] - centers[None, :, i, :]
        distances = np.linalg.norm(delta, axis=2) + np.eye(n) * 1e6
        hits[:, i] &= np.min(distances, axis=1) > 0.5 * widths[:, 0]
    ground = np.array(
        [
            [[x + w / 2, y + h / 2] for _, x, y, w, h, _ in frame["objects"]]
            for frame in ref
        ]
    ).transpose(1, 0, 2)
    err = np.linalg.norm(centers - ground, axis=2)
    passed = np.sum(hits, axis=1)
    relation = centers[0, :, 1] - centers[1, :, 1]
    summary = {
        "movie": movie.name,
        "min_both_scores": 0.55,
        "max_disagreement_width": 0.35,
        "confirmed": int(hits.sum()),
        "opportunities": n * 144,
        "all_confirmed_frames": int(hits.all(axis=0).sum()),
        "min_confirmed": int(hits.sum(axis=0).min()),
        "per_anchor_confirmed": passed.tolist(),
        "above_95_percent": int((passed / 144 >= 0.95).sum()),
        "position_median_px_confirmed": round(float(np.median(err[hits])), 2)
        if hits.any()
        else None,
        "position_p95_px_confirmed": round(float(np.percentile(err[hits], 95)), 2)
        if hits.any()
        else None,
        "left_minus_center_y_px": [
            float(relation[i]) if hits[:2, i].all() else None
            for i in (0, 24, 48, 72, 96, 120, 143)
        ],
    }
    print(summary, flush=True)
    items = [
        {
            "id": j + 1,
            "forward_xy_score": fwd[j].tolist(),
            "reverse_xy_score": rev[j].tolist(),
            "confirmed": hits[j].astype(int).tolist(),
        }
        for j in range(n)
    ]
    (d / "logs" / f"{stem}-track.json").write_text(
        json.dumps({"summary": summary, "tracks": items}, separators=(",", ":")) + "\n"
    )


if __name__ == "__main__":
    main()
