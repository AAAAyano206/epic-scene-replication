"""Export same-time source/candidate/difference frames for visual review."""
from pathlib import Path
import sys

import cv2 as cv
import numpy as np

cv.setNumThreads(1)
source, candidate, output = map(Path, sys.argv[1:])
a = cv.VideoCapture(str(source)); b = cv.VideoCapture(str(candidate))
selected = [0, 155, 175, 190, 250, 405]
rows = []
for frame in range(480):
    ok0, x = a.read(); ok1, y = b.read()
    assert ok0 and ok1
    if frame not in selected:
        continue
    difference = cv.absdiff(x, y)
    difference = np.clip(difference.astype(np.float32) * 5.0, 0, 255).astype(np.uint8)
    panels = []
    for image, label in ((x, "G37 ASSET"), (y, "G38 INVERSE"), (difference, "5X ABS DIFF")):
        image = cv.resize(image, (448, 208), interpolation=cv.INTER_AREA)
        cv.rectangle(image, (0, 0), (448, 27), (17, 23, 27), -1)
        cv.putText(image, f"{label}   F{frame}", (9, 19), cv.FONT_HERSHEY_DUPLEX, .54, (226, 238, 236), 1, cv.LINE_AA)
        panels.append(image)
    rows.append(np.hstack(panels))
a.release(); b.release()
output.parent.mkdir(parents=True, exist_ok=True)
assert cv.imwrite(str(output), np.vstack(rows), [cv.IMWRITE_JPEG_QUALITY, 96])
