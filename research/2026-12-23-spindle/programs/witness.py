#!/usr/bin/env python3
"""Render two auditable views of the stored Spindle physics timeline.

This is a diagnostic witness, not a final-picture render.  Every moving object,
component displacement, rope endpoint and contact marker is read from the same
480-tick solve.  The renderer uses face-level perspective depth sorting so the
views preserve the important front/behind relationships without requiring a
GPU or a second simulation.
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import subprocess as sp

import cv2 as cv
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EVIDENCE = HERE.parent / "evidence"
OUTPUTS = HERE.parent / "outputs"
RUNTIME = ROOT / ".runtime/spindle/witness"
WIDTH, HEIGHT = 1280, 720
PANEL_WIDTH = WIDTH // 2
HEADER = 48
FPS = 120
CONTACT_THRESHOLD_N = 500.0


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _quaternion(w: float, x: float, y: float, z: float) -> np.ndarray:
    """Return the active body-to-world rotation for a MuJoCo wxyz quaternion."""
    n = max(w * w + x * x + y * y + z * z, 1e-15)
    s = 2.0 / n
    return np.array([
        [1 - s * (y * y + z * z), s * (x * y - z * w), s * (x * z + y * w)],
        [s * (x * y + z * w), 1 - s * (x * x + z * z), s * (y * z - x * w)],
        [s * (x * z - y * w), s * (y * z + x * w), 1 - s * (x * x + y * y)],
    ], dtype="f8")


def _corners(centre: np.ndarray, half: np.ndarray, rotation: np.ndarray | None = None) -> np.ndarray:
    signs = np.array([
        [-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
        [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1],
    ], dtype="f8")
    points = signs * half
    if rotation is not None:
        points = points @ rotation.T
    return points + centre


FACES = (
    (0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1),
    (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0),
)


class Camera:
    def __init__(self, eye: np.ndarray, target: np.ndarray, focal: float, width: int, height: int):
        forward = target - eye
        forward /= np.linalg.norm(forward)
        right = np.cross(forward, np.array([0.0, 0.0, 1.0]))
        right /= np.linalg.norm(right)
        up = np.cross(right, forward)
        self.eye = eye
        self.basis = np.stack([right, up, forward])
        self.focal = focal
        self.centre = np.array([width * 0.5, height * 0.52])

    def project(self, points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        local = (points - self.eye) @ self.basis.T
        depth = local[:, 2]
        safe = np.maximum(depth, 0.05)
        screen = np.column_stack([
            self.centre[0] + self.focal * local[:, 0] / safe,
            self.centre[1] - self.focal * local[:, 1] / safe,
        ])
        return screen, depth


class View:
    def __init__(self, camera: Camera, width: int, height: int):
        self.camera = camera
        self.image = np.full((height, width, 3), (22, 25, 29), dtype="u1")
        self.primitives: list[tuple[float, str, object, tuple[int, int, int], int]] = []
        self.width = width
        self.height = height

    def ground(self, y0: float, y1: float) -> None:
        corners = np.array([[-9, y0, 0], [11, y0, 0], [11, y1, 0], [-9, y1, 0]], dtype="f8")
        p, d = self.camera.project(corners)
        if np.all(d > 0):
            cv.fillConvexPoly(self.image, np.rint(p).astype("i4"), (44, 48, 51), cv.LINE_AA)
        # Grid is drawn before solid meshes, so bodies occlude it.
        start = int(np.floor(y0 / 5) * 5)
        for y in range(start, int(y1) + 1, 5):
            self._draw_ground_line(np.array([[-9, y, .012], [11, y, .012]]), (66, 72, 76), 1)
        for x in (-6, -3, 0, 3, 6, 9):
            self._draw_ground_line(np.array([[x, y0, .014], [x, y1, .014]]), (60, 67, 71), 1)

    def _draw_ground_line(self, points: np.ndarray, colour: tuple[int, int, int], thickness: int) -> None:
        p, d = self.camera.project(points)
        if np.all(d > 0):
            cv.line(self.image, tuple(np.rint(p[0]).astype(int)), tuple(np.rint(p[1]).astype(int)), colour, thickness, cv.LINE_AA)

    def box(self, centre: np.ndarray, half: np.ndarray, rotation: np.ndarray | None,
            colour: tuple[int, int, int], outline: tuple[int, int, int] = (8, 10, 12)) -> None:
        vertices = _corners(centre, half, rotation)
        p, depth = self.camera.project(vertices)
        for face in FACES:
            indices = np.asarray(face)
            if np.any(depth[indices] <= .05):
                continue
            normal = np.cross(vertices[face[1]] - vertices[face[0]], vertices[face[2]] - vertices[face[0]])
            light = .55 + .45 * abs(float(normal[2])) / max(np.linalg.norm(normal), 1e-6)
            shade = tuple(int(np.clip(v * light, 0, 255)) for v in colour)
            polygon = np.rint(p[indices]).astype("i4")
            self.primitives.append((float(depth[indices].mean()), "poly", polygon, shade, 1))
            self.primitives.append((float(depth[indices].mean()) - 1e-4, "outline", polygon, outline, 1))

    def line(self, a: np.ndarray, b: np.ndarray, colour: tuple[int, int, int], thickness: int = 2,
             overlay: bool = False) -> None:
        p, d = self.camera.project(np.stack([a, b]))
        if np.all(d > .05):
            depth = -1.0 if overlay else float(d.mean())
            self.primitives.append((depth, "line", p, colour, thickness))

    def point(self, point: np.ndarray, colour: tuple[int, int, int], radius: int,
              overlay: bool = False) -> None:
        p, d = self.camera.project(point[None])
        if d[0] > .05:
            depth = -1.0 if overlay else float(d[0]) - 1e-3
            self.primitives.append((depth, "point", p[0], colour, radius))

    def flush(self) -> np.ndarray:
        for _, kind, geometry, colour, size in sorted(self.primitives, key=lambda item: item[0], reverse=True):
            if kind == "poly":
                cv.fillConvexPoly(self.image, geometry, colour, cv.LINE_AA)
            elif kind == "outline":
                cv.polylines(self.image, [geometry], True, colour, size, cv.LINE_AA)
            elif kind == "line":
                p = np.rint(geometry).astype(int)
                cv.line(self.image, tuple(p[0]), tuple(p[1]), colour, size, cv.LINE_AA)
            else:
                cv.circle(self.image, tuple(np.rint(geometry).astype(int)), size, colour, -1, cv.LINE_AA)
        return self.image


def _body_point(position: np.ndarray, rotation: np.ndarray, local: np.ndarray) -> np.ndarray:
    return position + rotation @ local


def _draw_car(view: View, row: np.void) -> None:
    position = np.array([row["x"], row["y"], row["z"]])
    rotation = _quaternion(row["qw"], row["qx"], row["qy"], row["qz"])
    view.box(_body_point(position, rotation, np.array([.065, 0, -.118])), np.array([.80, 2.22, .24]), rotation, (155, 164, 171))
    # The fixed roof sheet makes individual post shortening visually legible.
    roof_z = .75 - float(np.mean([row[f"d{i}"] for i in range(4)]))
    view.box(_body_point(position, rotation, np.array([0, 0, roof_z])), np.array([.66, 1.18, .045]), rotation, (176, 184, 189))
    for i, (x, y) in enumerate(((-.62, -.90), (.62, -.90), (-.62, .86), (.62, .86))):
        compression = float(row[f"d{i}"])
        centre = _body_point(position, rotation, np.array([x, y, .646 - compression]))
        view.box(centre, np.array([.086, .26, .086]), rotation, (230, 164, 67))
    # Existing door damage is a persistent local material state.
    door = float(row["door"])
    door_centre = _body_point(position, rotation, np.array([-1.002 + door, 0, .100]))
    view.box(door_centre, np.array([.062, 1.38, .27]), rotation, (202, 125, 55))
    for x, y in ((-.58, -1.43), (.78, -1.43), (-.58, 1.43), (.78, 1.43)):
        centre = _body_point(position, rotation, np.array([x, y, -.449]))
        view.box(centre, np.array([.30, .34, .30]), rotation, (28, 31, 34))


def _draw_scene(view: View, row: np.void, contacts: np.ndarray, history: np.ndarray) -> None:
    car = np.array([row["x"], row["y"], row["z"]])
    vault = np.array([row["bx"], row["by"], row["bz"]])
    qbox = _quaternion(row["bw"], row["bi"], row["bj"], row["bk"])
    y_min = min(car[1], vault[1], row["ty0"], row["ty1"]) - 8
    y_max = max(car[1], vault[1], row["ty0"], row["ty1"]) + 8
    view.ground(y_min, y_max)
    view.box(np.array([5.93, 13.4, .135]), np.array([.15, 5, .135]), None, (86, 93, 96))
    _draw_car(view, row)
    view.box(vault, np.array([1.32, 1.10, 1.15]), qbox, (80, 99, 111))
    anchors = (np.array([-.85, 1.03, -.52]), np.array([.85, 1.03, -.52]))
    for j in range(2):
        truck = np.array([row[f"tx{j}"], row[f"ty{j}"], .81])
        view.box(truck, np.array([.93, 2.12, .72]), None, (49, 111, 166) if j == 0 else (171, 113, 47))
        attach = _body_point(vault, qbox, anchors[j])
        tow = truck + np.array([0, -2, -.15])
        tension = float(row[f"force{j}"])
        view.line(attach, tow, (80, 174, 232) if tension > 100 else (94, 98, 102), 3 if tension > 100 else 1)
    for p in history:
        view.point(np.array([p["x"], p["y"], max(p["z"], .025)]), (210, 100, 45), 2)
    for p in contacts:
        if p["force"] >= CONTACT_THRESHOLD_N:
            radius = int(np.clip(3 + np.log1p(p["force"] / 1000), 3, 8))
            origin = np.array([p["x"], p["y"], max(p["z"], .03)])
            # A short witness pin keeps a contact readable even when the exact
            # point lies behind the near roof edge.  Its foot remains the
            # recorded contact position.
            witness = origin + np.array([0, 0, .82])
            view.line(origin, witness, (34, 161, 255), 2, overlay=True)
            view.point(witness, (34, 161, 255), radius + 1, overlay=True)


def _label(image: np.ndarray, text: str, position: tuple[int, int], scale: float = .47,
           colour: tuple[int, int, int] = (222, 230, 234), thickness: int = 1) -> None:
    cv.putText(image, text, position, cv.FONT_HERSHEY_SIMPLEX, scale, colour, thickness, cv.LINE_AA)


def _frame(row: np.void, contacts: np.ndarray, history: np.ndarray) -> np.ndarray:
    car = np.array([row["x"], row["y"], row["z"]])
    convoy_y = float(np.mean([row["by"], row["ty0"], row["ty1"]]))
    centre_x = float(np.mean([row["x"], row["bx"], row["tx0"], row["tx1"]]))
    midpoint = np.array([centre_x, (row["y"] + convoy_y) * .5, .5])
    span = max(convoy_y - row["y"], 15.0)
    wide_eye = np.array([
        midpoint[0] - max(13.0, span * .33),
        row["y"] - max(12.0, span * .15),
        midpoint[2] + max(10.0, span * .20),
    ])
    wide = View(Camera(wide_eye, midpoint, 500, PANEL_WIDTH, HEIGHT - HEADER), PANEL_WIDTH, HEIGHT - HEADER)
    near_eye = car + np.array([-8.7, -10.2, 6.2])
    near_target = car + np.array([0, .4, -.05])
    close = View(Camera(near_eye, near_target, 760, PANEL_WIDTH, HEIGHT - HEADER), PANEL_WIDTH, HEIGHT - HEADER)
    _draw_scene(wide, row, contacts, history)
    _draw_scene(close, row, contacts, history)
    canvas = np.full((HEIGHT, WIDTH, 3), (13, 17, 21), dtype="u1")
    canvas[HEADER:, :PANEL_WIDTH] = wide.flush()
    canvas[HEADER:, PANEL_WIDTH:] = close.flush()
    cv.line(canvas, (PANEL_WIDTH, 0), (PANEL_WIDTH, HEIGHT), (74, 82, 88), 1)
    _label(canvas, "WIDE / unified 3D timeline", (17, 29), .58, (231, 237, 239))
    _label(canvas, "CLOSE / component state + true contact", (PANEL_WIDTH + 17, 29), .58, (231, 237, 239))
    separation = row["by"] - row["y"]
    compression = max(float(row[f"p{i}"]) for i in range(4)) * 1000
    force = sum(float(row[f"n{i}"]) for i in range(4)) / 1000
    speed = float(np.hypot(row["vx"], row["vy"]))
    lines = [
        f"t {row['tick']/120:5.2f} s    vault longitudinal gap {separation:5.1f} m    car {speed:4.1f} m/s",
        f"door plastic {row['door']*1000:5.1f} mm    roof plastic max {compression:5.1f} mm    roof load {force:6.1f} kN",
        f"rope L/R {row['force0']/1000:4.1f}/{row['force1']/1000:4.1f} kN    orange = current roof contact    blue = recent contact history",
    ]
    y = HEIGHT - 55
    for line in lines:
        cv.rectangle(canvas, (8, y - 16), (WIDTH - 8, y + 4), (12, 16, 20), -1)
        _label(canvas, line, (16, y), .43)
        y += 18
    return canvas


def _writer(path: Path, fps: int) -> sp.Popen:
    return sp.Popen([
        "ffmpeg", "-loglevel", "error", "-nostdin", "-y", "-f", "rawvideo",
        "-pix_fmt", "bgr24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(fps), "-i", "-",
        "-an", "-c:v", "libx264", "-preset", "fast", "-threads", "2", "-crf", "18",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path),
    ], stdin=sp.PIPE)


def main() -> None:
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    RUNTIME.mkdir(parents=True, exist_ok=True)
    states = np.genfromtxt(EVIDENCE / "states.csv", delimiter=",", names=True)
    contacts = np.genfromtxt(EVIDENCE / "contacts.csv", delimiter=",", names=True)
    if len(states) != 480 or set(states.dtype.names or ()) < {"tick", "x", "y", "z", "qw", "door", "p0", "d0", "n0"}:
        raise RuntimeError("unexpected Spindle state schema")
    if len(contacts) != 4 * len(states):
        raise RuntimeError("expected four contact rows per physics tick")
    normal = _writer(OUTPUTS / "witness.mp4", FPS)

    for index, row in enumerate(states):
        current = contacts[contacts["tick"] == index]
        recent = contacts[(contacts["tick"] >= max(0, index - 34)) & (contacts["tick"] < index) & (contacts["force"] >= CONTACT_THRESHOLD_N)]
        frame = _frame(row, current, recent[::4])
        normal.stdin.write(frame.tobytes())

        if index in (0, 160, 240, 320, 479):
            cv.imwrite(str(RUNTIME / f"tick-{index:03d}.jpg"), frame)
    for process in (normal,):
        process.stdin.close()
        if process.wait() != 0:
            raise RuntimeError("ffmpeg failed")
    sp.run(["ffmpeg","-nostdin","-v","error","-y","-i",str(OUTPUTS/"witness.mp4"),
            "-an","-c:v","copy","-bsf:v","setts=pts=4*PTS:dts=4*DTS:duration=4*DURATION",
            "-movflags","+faststart",str(OUTPUTS/"witness-slow.mp4")],check=True)
    audit = {
        "role": "independent two-view diagnostic, not final picture",
        "states_sha256": _sha256(EVIDENCE / "states.csv"),
        "contacts_sha256": _sha256(EVIDENCE / "contacts.csv"),
        "model_sha256": _sha256(EVIDENCE / "model.xml"),
        "frames": 480,
        "source_hz": 120,
        "normal_fps": 120,
        "slow_fps": 30,
        "normal_sha256": _sha256(OUTPUTS / "witness.mp4"),
        "slow_sha256": _sha256(OUTPUTS / "witness-slow.mp4"),
    }
    (RUNTIME / "audit.json").write_text(json.dumps(audit, indent=2) + "\n")
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()
