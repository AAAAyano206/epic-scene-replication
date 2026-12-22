#!/usr/bin/env python3
"""Build conservative, image-aligned panel observations for G12.

The 3D landmarks supply topology only. Eight frames were digitised on the
actual G10 guide and the window edges checked at higher magnification.
Missing observations are assigned zero confidence.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import cv2 as cv
import numpy as np


HERE = Path(__file__).resolve().parent
FOUNDRY = HERE.parent
PROJECT = FOUNDRY.parent
VIDEO = FOUNDRY / "g10/programs/motion.mp4"
GEOMETRY = FOUNDRY / "geometry/target.npz"
OCCLUSION = FOUNDRY / "geometry/occlusion.npz"
PHASE = FOUNDRY / "g10/programs/phase.csv"
PARTS = (
    "roof_rail",
    "rear_pillar",
    "rear_panel",
    "old_damage_door",
    "roof_road_edge",
    "wheel_arch",
)
COLORS = ((68, 224, 255), (255, 92, 92), (97, 238, 118),
          (255, 167, 61), (230, 102, 255), (111, 179, 255))

# Manually digitised on the actual 1344x624 G10 guide.  Each row follows one
# visible painted or silhouette edge.  Intermediate frames are interpolated;
# the confidence windows below prevent interpolation through occlusion.
KEYFRAMES = {
    25: np.array([
        [(650, 210), (700, 195), (760, 200), (815, 220), (850, 250)],
        [(620, 230), (600, 250), (585, 270), (570, 295), (560, 320)],
        [(560, 320), (535, 335), (515, 355), (500, 380), (480, 400)],
        [(680, 215), (700, 250), (730, 300), (760, 350), (810, 380)],
        [(470, 530), (550, 530), (650, 525), (750, 515), (850, 500)],
        [(570, 230), (585, 195), (625, 180), (665, 195), (680, 230)],
    ], dtype="f4"),
    31: np.array([
        [(650, 235), (700, 220), (750, 215), (800, 225), (845, 245)],
        [(645, 245), (625, 255), (610, 275), (590, 295), (575, 315)],
        [(570, 315), (540, 330), (510, 350), (490, 365), (470, 375)],
        [(680, 235), (700, 280), (730, 340), (770, 385), (820, 400)],
        [(430, 520), (500, 520), (600, 515), (700, 505), (800, 490)],
        [(585, 220), (600, 185), (640, 170), (680, 190), (690, 225)],
    ], dtype="f4"),
    34: np.array([
        [(675, 245), (730, 225), (780, 220), (825, 235), (855, 260)],
        [(650, 240), (630, 250), (610, 270), (595, 295), (580, 320)],
        [(580, 320), (550, 335), (520, 350), (490, 365), (460, 380)],
        [(685, 235), (700, 275), (735, 330), (775, 375), (825, 390)],
        [(390, 525), (470, 520), (580, 515), (690, 505), (800, 485)],
        [(600, 220), (625, 180), (670, 170), (710, 195), (715, 235)],
    ], dtype="f4"),
    38: np.array([
        [(695, 270), (740, 250), (790, 250), (835, 270), (865, 300)],
        [(680, 260), (655, 270), (630, 295), (610, 325), (600, 355)],
        [(600, 355), (565, 365), (525, 370), (480, 365), (435, 355)],
        [(700, 255), (710, 290), (735, 330), (770, 365), (815, 380)],
        [(355, 515), (435, 515), (535, 510), (650, 500), (765, 485)],
        [(640, 250), (660, 205), (700, 190), (740, 210), (750, 250)],
    ], dtype="f4"),
    40: np.array([
        [(700, 280), (745, 265), (795, 265), (835, 285), (865, 310)],
        [(690, 275), (665, 290), (640, 320), (610, 350), (590, 380)],
        [(590, 380), (550, 375), (500, 360), (450, 340), (405, 325)],
        [(710, 275), (725, 310), (750, 345), (785, 380), (825, 400)],
        [(345, 520), (430, 520), (535, 515), (650, 510), (780, 500)],
        [(660, 270), (680, 225), (720, 210), (755, 230), (765, 270)],
    ], dtype="f4"),
    45: np.array([
        [(710, 285), (755, 270), (800, 270), (840, 290), (870, 315)],
        [(690, 285), (665, 300), (640, 330), (610, 360), (585, 390)],
        [(390, 330), (440, 325), (490, 340), (535, 365), (580, 395)],
        [(720, 285), (735, 320), (760, 355), (795, 390), (835, 410)],
        [(330, 525), (420, 525), (530, 520), (650, 515), (785, 505)],
        [(650, 265), (670, 220), (710, 210), (750, 230), (760, 270)],
    ], dtype="f4"),
    50: np.array([
        [(720, 285), (765, 270), (810, 275), (850, 295), (875, 320)],
        [(690, 290), (665, 310), (640, 340), (610, 370), (580, 400)],
        [(330, 330), (390, 320), (450, 330), (510, 365), (565, 400)],
        [(725, 290), (740, 325), (765, 360), (800, 395), (840, 415)],
        [(315, 530), (410, 530), (525, 525), (650, 520), (790, 510)],
        [(650, 265), (680, 215), (725, 205), (765, 230), (770, 275)],
    ], dtype="f4"),
    55: np.array([
        [(725, 290), (770, 275), (815, 280), (855, 300), (880, 325)],
        [(690, 295), (665, 315), (640, 345), (610, 375), (575, 405)],
        [(300, 340), (365, 325), (430, 335), (495, 370), (550, 405)],
        [(730, 295), (745, 330), (770, 365), (805, 400), (845, 420)],
        [(300, 535), (400, 535), (520, 530), (650, 525), (795, 515)],
        [(650, 270), (680, 220), (725, 210), (770, 235), (775, 280)],
    ], dtype="f4"),
}

cv.setNumThreads(1)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


# Second pass on enlarged window and door boundaries. The lower edge describes
# the roof silhouette before impact, not a road contact measurement.
for frame,door,rail,lower in [
 (25,[(650,255),(692,245),(720,236),(761,229),(790,227)],[(660,291),(707,282),(751,270),(795,261),(820,239)],[(829,245),(840,290),(849,340),(847,390),(832,425)]),
 (31,[(668,244),(702,233),(733,223),(767,215),(800,213)],[(684,290),(725,272),(764,258),(798,245),(824,241)],[(838,264),(841,315),(832,368),(820,413),(796,458)]),
 (34,[(690,244),(722,232),(756,226),(785,218),(809,216)],[(718,309),(745,293),(778,280),(810,271),(840,267)],[(850,294),(837,338),(818,383),(794,418),(765,453)]),
 (38,[(739,301),(766,293),(795,285),(818,280),(852,278)],[(746,359),(780,344),(811,335),(844,328),(862,325)],[(855,353),(842,387),(825,417),(804,437),(779,452)]),
 (40,[(737,323),(770,314),(799,307),(828,301),(857,296)],[(745,400),(774,385),(809,370),(837,361),(854,354)],[(842,380),(824,421),(805,451),(780,477),(755,488)])]:
    KEYFRAMES[frame][0]=rail
    KEYFRAMES[frame][3]=door
    KEYFRAMES[frame][4]=lower

def line_confidence(gray: np.ndarray, points: np.ndarray, base: np.ndarray) -> np.ndarray:
    gradient = cv.magnitude(cv.Sobel(gray, cv.CV_32F, 1, 0), cv.Sobel(gray, cv.CV_32F, 0, 1))
    smooth = cv.GaussianBlur(gradient, (7, 7), 1.2)
    x = np.clip(np.rint(points[:, 0]).astype(int), 0, gray.shape[1] - 1)
    y = np.clip(np.rint(points[:, 1]).astype(int), 0, gray.shape[0] - 1)
    evidence = np.clip(smooth[y, x] / 120.0, 0.0, 1.0)
    inside = ((points[:, 0] >= 0) & (points[:, 0] < gray.shape[1]) &
              (points[:, 1] >= 0) & (points[:, 1] < gray.shape[0]))
    return (base * (0.35 + 0.65 * evidence) * inside).astype("f4")


def build() -> tuple[np.ndarray, np.ndarray, dict]:
    xy = np.zeros((96, 6, 5, 2), dtype="f4")
    confidence = np.zeros((96, 6, 5), dtype="f4")
    keys = np.array(sorted(KEYFRAMES))
    stack = np.stack([KEYFRAMES[int(frame)] for frame in keys])
    for part in range(6):
        for point in range(5):
            for axis in range(2):
                xy[25:56, part, point, axis] = np.interp(
                    np.arange(25, 56), keys, stack[:, part, point, axis]
                )
    cap = cv.VideoCapture(str(VIDEO))
    frames = []
    for frame in range(96):
        ok, image = cap.read()
        assert ok
        frames.append(image)
        if not 25 <= frame <= 55:
            continue
        # Manual visibility windows come from the contact sheet.  Zero means
        # the edge is hidden or fused in the guide, not that it exists there.
        visible = (frame <= 39, frame <= 40, True, frame <= 41,
                   25 <= frame <= 39, 29 <= frame <= 55)
        gray = cv.cvtColor(image, cv.COLOR_BGR2GRAY)
        for part, usable in enumerate(visible):
            if usable:
                confidence[frame, part] = line_confidence(
                    gray, xy[frame, part], np.full(5, .88, dtype="f4")
                )
    cap.release()
    assert xy.shape == (96, 6, 5, 2) and confidence.shape == (96, 6, 5)
    assert xy.dtype == confidence.dtype == np.float32
    assert np.isfinite(xy).all() and np.isfinite(confidence).all()
    assert np.all(confidence[:25] == 0) and np.all(confidence[56:] == 0)
    assert np.all(np.count_nonzero(confidence[31:39], axis=(0, 2)) > 0)
    report = {
        "schema": "g12-panel-observations-v1",
        "parts": list(PARTS),
        "shape": {"xy": list(xy.shape), "confidence": list(confidence.shape)},
        "input": {"video": sha256(VIDEO), "geometry": sha256(GEOMETRY),
                  "occlusion": sha256(OCCLUSION), "phase": sha256(PHASE)},
        "method": "manual keyframes on actual G10 pixels with linear inter-frame propagation",
        "keyframes": keys.tolist(),
        "topology_reference_only": sha256(GEOMETRY),
        "manual_visibility": {"roof_rail": [25, 39], "rear_pillar": [25, 40],
                              "rear_panel": [25, 55], "old_damage_door": [25, 41],
                              "roof_road_edge": [25, 39], "wheel_arch": [29, 55]},
        "valid_points_by_part": {PARTS[i]: int(np.count_nonzero(confidence[:, i])) for i in range(6)},
        "warning": "zero confidence is missing visual evidence; do not infer hidden structure",
    }
    return xy, confidence, {"report": report, "frames": frames}


def draw(xy: np.ndarray, confidence: np.ndarray, frames: list[np.ndarray], path: Path,
         selected: tuple[int, ...], columns: int) -> None:
    tiles = []
    for frame in selected:
        image = frames[frame].copy()
        for part, color in enumerate(COLORS):
            points = xy[frame, part]
            good = confidence[frame, part] > 0
            for index in range(4):
                if good[index] and good[index + 1]:
                    cv.line(image, tuple(np.rint(points[index]).astype(int)),
                            tuple(np.rint(points[index + 1]).astype(int)), color, 3, cv.LINE_AA)
            for point in points[good]:
                cv.circle(image, tuple(np.rint(point).astype(int)), 4, color, -1, cv.LINE_AA)
        cv.rectangle(image, (0, 0), (100, 35), (12, 17, 22), -1)
        cv.putText(image, f"F{frame}", (12, 27), cv.FONT_HERSHEY_SIMPLEX, .75,
                   (255, 255, 255), 2, cv.LINE_AA)
        tiles.append(cv.resize(image, (672, 312), interpolation=cv.INTER_AREA))
    rows = [np.hstack(tiles[start:start + columns]) for start in range(0, len(tiles), columns)]
    sheet = np.vstack(rows)
    assert cv.imwrite(str(path), sheet, [cv.IMWRITE_JPEG_QUALITY, 95])


def main() -> None:
    xy, confidence, data = build()
    programs = HERE / "programs"
    evidence = HERE / "evidence"
    programs.mkdir(exist_ok=True)
    evidence.mkdir(exist_ok=True)
    np.savez_compressed(programs / "panels.npz", xy=xy, confidence=confidence,
                        names=np.array(PARTS))
    (programs / "panels.json").write_text(json.dumps(data["report"], indent=2) + "\n")
    draw(xy, confidence, data["frames"], evidence / "panels-overlay.jpg",
         (25, 28, 31, 34, 36, 38, 40, 44, 50, 55), 5)
    draw(xy, confidence, data["frames"], evidence / "panels-focus.jpg",
         tuple(range(31, 39)), 4)
    print(json.dumps(data["report"], indent=2))


if __name__ == "__main__":
    main()
