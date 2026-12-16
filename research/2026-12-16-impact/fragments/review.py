#!/usr/bin/env python3
"""Export an event board and a 2x crop comparison from a configured take."""
import argparse
import json
from pathlib import Path
import cv2
import numpy as np

cv2.setNumThreads(1)
HERE = Path(__file__).resolve().parent


def frame(path: Path, number: int) -> np.ndarray:
    capture = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    capture.set(cv2.CAP_PROP_POS_FRAMES, number)
    ok, image = capture.read()
    capture.release()
    if not ok:
        raise RuntimeError(f"cannot decode {path.name}:{number}")
    return image


def main(config_path: Path) -> None:
    config = json.loads(config_path.read_text())
    source = (config_path.parent / config["input"]).resolve()
    result = (config_path.parent / config["output"]).resolve()
    frames = tuple(int(x) for x in config["review_frames"])
    close_frames = set(int(x) for x in config["closeup_frames"])
    x0, y0, x1, y1 = (int(x) for x in config["closeup_crop"])
    shots = HERE / "shots"
    shots.mkdir(parents=True, exist_ok=True)
    board = []
    close = []
    for number in frames:
        image = frame(result, number)
        thumb = cv2.resize(image, (448, 256), interpolation=cv2.INTER_AREA)
        cv2.putText(thumb, f"frame {number}", (9, 27), cv2.FONT_HERSHEY_SIMPLEX,
                    0.66, (20, 235, 245), 2, cv2.LINE_AA)
        board.append(thumb)
        if number in close_frames:
            before = frame(source, number)[y0:y1, x0:x1]
            after = image[y0:y1, x0:x1]
            before = cv2.resize(before, (576, 288), interpolation=cv2.INTER_AREA)
            after = cv2.resize(after, (576, 288), interpolation=cv2.INTER_AREA)
            cv2.putText(before, f"source {number}", (8, 25), 0, 0.64, (20, 235, 245), 2)
            cv2.putText(after, f"fragments {number}", (8, 25), 0, 0.64, (20, 235, 245), 2)
            close.append(np.hstack((before, after)))
    event = np.vstack((np.hstack(board[:4]), np.hstack(board[4:])))
    stem = result.stem
    if not cv2.imwrite(str(shots / f"{stem}-event-board.jpg"), event, [cv2.IMWRITE_JPEG_QUALITY, 94]):
        raise RuntimeError("cannot write event board")
    if not cv2.imwrite(str(shots / f"{stem}-closeup-ab.jpg"), np.vstack(close), [cv2.IMWRITE_JPEG_QUALITY, 94]):
        raise RuntimeError("cannot write closeup board")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("config", type=Path, nargs="?", default=HERE / "calibration.json")
    main(parser.parse_args().config.resolve())
