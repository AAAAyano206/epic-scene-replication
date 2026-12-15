"""Read the direction of the A on the wheel center, independent of the tire dot."""

import json
import sys
from pathlib import Path

import cv2
import numpy as np

P = Path(__file__).resolve().parent
L = P / "logs"
G = json.loads((L / "geometry.json").read_text())
src = np.float32([[0, 0], [1, 0], [0, 1], [-1, 0], [0, -1]])
angles = np.linspace(0, np.pi * 2, 720, endpoint=False)
r = np.linspace(0.004, 0.019, 16) / 0.311
a = np.float32(
    np.stack([r[:, None] * np.sin(angles), r[:, None] * np.cos(angles)], axis=-1)
)


def code(frame, geometry):
    # Geometric wheel bounds provide rectification and center only. No rotation is supplied.
    circle = np.float32(geometry["circle"])
    H = cv2.findHomography(src, circle, 0)[0]
    xy = cv2.perspectiveTransform(a, H)
    xy += 0.75 * (np.array(geometry["features"][0]) - circle[0])
    face = cv2.remap(frame, xy, None, cv2.INTER_LINEAR)
    signal = face[:, :, 2].astype(np.float32)
    signal -= signal.mean(1, keepdims=True)
    return np.fft.rfft(signal / np.maximum(signal.std(1, keepdims=True), 3), axis=1)


def inspect(p, step):
    capture = cv2.VideoCapture(str(p))
    seq = []
    while True:
        ok, image = capture.read()
        if not ok:
            break
        g = G[step * len(seq)]
        pattern = code(image, g)
        if not seq:
            base = pattern
        corr = np.fft.irfft((pattern * np.conj(base)).sum(0))
        seq.append(np.argmax(corr) * 2 * np.pi / len(corr))
    capture.release()
    unwrapped = np.unwrap(seq)
    expected = np.unwrap([G[i * step]["valve_phase"] for i in range(len(seq))])
    err = np.degrees(unwrapped - expected + expected[0])
    deltas = np.degrees(np.diff(unwrapped))
    result = dict(
        frames=len(seq),
        turns=float(unwrapped[-1] / (2 * np.pi)),
        abs_error_p95_deg=float(np.percentile(abs(err), 95)),
        max_error_deg=float(max(abs(err))),
        steps_degrees=[float(deltas.min()), float(deltas.max())],
        reverse_or_still_steps=int((deltas <= 0).sum()),
    )
    print(p.name, result, flush=True)
    return result


folder = Path(sys.argv[1]) if len(sys.argv) > 1 else P / "outputs"
summary = {
    k: inspect(folder / (k + ".mp4"), step)
    for k, step in [("tracking", 2), ("quarter", 1)]
}
if len(sys.argv) == 1:
    assert [v["frames"] for v in summary.values()] == [240, 480]
    (L / "hub.json").write_text(json.dumps(summary, indent=2) + "\n")
    assert all(
        v["reverse_or_still_steps"] == 0 and v["abs_error_p95_deg"] < 3
        for v in summary.values()
    )
