#!/usr/bin/env python3
from pathlib import Path
import json
import cv2
import numpy as np

cv2.setNumThreads(1)
HERE = Path(__file__).resolve().parent


def read(path: Path, number: int) -> np.ndarray:
    capture = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    capture.set(cv2.CAP_PROP_POS_FRAMES, number)
    ok, frame = capture.read()
    capture.release()
    if not ok:
        raise RuntimeError(f"decode failed at {number}")
    return frame


def main() -> None:
    config = json.loads((HERE / "calibration.json").read_text())
    source = (HERE / config["input"]).resolve()
    output = (HERE / config["output"]).resolve()
    frames = [int(x) for x in config["review_frames"]]
    board, close = [], []
    for number in frames:
        result = read(output, number)
        thumb = cv2.resize(result, (448, 256), interpolation=cv2.INTER_AREA)
        cv2.putText(thumb, str(number), (9, 28), 0, .76, (20, 238, 245), 2, cv2.LINE_AA)
        board.append(thumb)
        if number in (92, 100, 108, 132, 157):
            before = read(source, number)[350:525, 450:720]
            after = result[350:525, 450:720]
            before = cv2.resize(before, (540, 350), interpolation=cv2.INTER_CUBIC)
            after = cv2.resize(after, (540, 350), interpolation=cv2.INTER_CUBIC)
            cv2.putText(before, f"source {number}", (8, 27), 0, .68, (20, 238, 245), 2)
            cv2.putText(after, f"held {number}", (8, 27), 0, .68, (20, 238, 245), 2)
            close.append(np.hstack((before, after)))
    (HERE / "shots").mkdir(exist_ok=True)
    cv2.imwrite(str(HERE / "shots" / "event-board.jpg"),
                np.vstack((np.hstack(board[:4]), np.hstack(board[4:]))),
                [cv2.IMWRITE_JPEG_QUALITY, 94])
    cv2.imwrite(str(HERE / "shots" / "door-ab.jpg"), np.vstack(close),
                [cv2.IMWRITE_JPEG_QUALITY, 94])


if __name__ == "__main__":
    main()
