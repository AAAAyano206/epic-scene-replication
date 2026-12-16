#!/usr/bin/env python3
"""Renderer adapter for V14 glass.

`Glass(root).mesh(frame)` returns flattened triangles as float32 rows with
columns `xyz normal rgb tag`.  World-space rows must not be transformed by the
vehicle matrix again.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np


TAG_CRACK = 31.0
TAG_RETAINED_GLASS = 32.0
TAG_FREE_GLASS = 33.0


def triangle_rows(vertices: np.ndarray, faces: np.ndarray, colour: np.ndarray, tag: float) -> list[np.ndarray]:
    if not len(faces):
        return []
    triangles = vertices[np.asarray(faces, dtype=np.int64)]
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    lengths = np.linalg.norm(normals, axis=1)
    valid = lengths >= 1.0e-10
    if not np.any(valid):
        return []
    triangles = triangles[valid]
    normals = normals[valid] / lengths[valid, None]
    count = len(triangles)
    values = np.concatenate(
        (
            triangles,
            np.repeat(normals[:, None, :], 3, axis=1),
            np.broadcast_to(colour, (count, 3, 3)),
            np.full((count, 3, 1), tag),
        ),
        axis=2,
    )
    return [values.reshape(-1, 10)]


def strip_rows(start: np.ndarray, end: np.ndarray, surface_normal: np.ndarray, width: float, colour: np.ndarray) -> list[np.ndarray]:
    direction = end - start
    length = float(np.linalg.norm(direction))
    if length < 1.0e-8:
        return []
    direction /= length
    side = np.cross(surface_normal, direction)
    side_length = float(np.linalg.norm(side))
    if side_length < 1.0e-8:
        side = np.cross(np.array((0.0, 0.0, 1.0)), direction)
        side_length = float(np.linalg.norm(side))
    if side_length < 1.0e-8:
        return []
    side *= width / side_length
    quad = np.asarray((start - side, end - side, end + side, start + side))
    return triangle_rows(quad, np.asarray(((0, 1, 2), (0, 2, 3))), colour, TAG_CRACK)


def strip_rows_batch(
    start: np.ndarray,
    end: np.ndarray,
    surface_normal: np.ndarray,
    width: np.ndarray,
    colour: np.ndarray,
) -> list[np.ndarray]:
    if not len(start):
        return []
    direction = end - start
    lengths = np.linalg.norm(direction, axis=1)
    valid = lengths >= 1.0e-8
    if not np.any(valid):
        return []
    start = start[valid]
    end = end[valid]
    surface_normal = surface_normal[valid]
    width = width[valid]
    direction = direction[valid] / lengths[valid, None]
    side = np.cross(surface_normal, direction)
    side_lengths = np.linalg.norm(side, axis=1)
    fallback = side_lengths < 1.0e-8
    if np.any(fallback):
        side[fallback] = np.cross(np.array((0.0, 0.0, 1.0)), direction[fallback])
        side_lengths = np.linalg.norm(side, axis=1)
    valid = side_lengths >= 1.0e-8
    side = side[valid] * (width[valid] / side_lengths[valid])[:, None]
    quad = np.stack((start[valid] - side, end[valid] - side, end[valid] + side, start[valid] + side), axis=1)
    triangles = quad[:, ((0, 1, 2), (0, 2, 3)), :].reshape(-1, 3, 3)
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1.0e-10)
    count = len(triangles)
    values = np.concatenate(
        (
            triangles,
            np.repeat(normals[:, None, :], 3, axis=1),
            np.broadcast_to(colour, (count, 3, 3)),
            np.full((count, 3, 1), TAG_CRACK),
        ),
        axis=2,
    )
    return [values.reshape(-1, 10)]


class Glass:
    """Load one V14 structure track and expose render-ready world triangles."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self.path = self.root / "structure/glass-120hz.npz"
        # NPZ members are individually compressed.  Preloading once avoids a
        # decompression and zip-directory lookup for every rendered frame.
        with np.load(self.path, allow_pickle=False) as source:
            self._data = {name: source[name] for name in source.files}
        self.frames = int(self._data["frames"])
        self.fps = int(self._data["fps"])
        self._laminated_faces = self._data["laminated_faces"]
        self._component_faces = self._data["component_faces"]
        piece_faces = self._data["side_piece_faces"]
        face_count = self._data["side_piece_face_count"]
        face_piece: list[np.ndarray] = []
        face_local: list[np.ndarray] = []
        face_surface: list[np.ndarray] = []
        edge_piece: list[np.ndarray] = []
        edge_start: list[np.ndarray] = []
        edge_end: list[np.ndarray] = []
        for piece, count in enumerate(self._data["side_piece_vertex_count"]):
            faces = piece_faces[piece, : int(face_count[piece])]
            face_piece.append(np.full(len(faces), piece, dtype=np.int16))
            face_local.append(faces)
            perimeter = int(count) // 2
            surface_count = 2 * max(perimeter - 2, 0)
            face_surface.append(np.arange(len(faces)) < surface_count)
            edge_piece.append(np.full(perimeter, piece, dtype=np.int16))
            edge_start.append(np.arange(perimeter, dtype=np.int16))
            edge_end.append(np.roll(np.arange(perimeter, dtype=np.int16), -1))
        self._face_piece = np.concatenate(face_piece)
        self._face_local = np.concatenate(face_local)
        self._face_surface = np.concatenate(face_surface)
        self._edge_piece = np.concatenate(edge_piece)
        self._edge_start = np.concatenate(edge_start)
        self._edge_end = np.concatenate(edge_end)
        # Stable, material-space variation of reflected crack glints. A crack is
        # visible before a pane lets go, but only a fraction catches the sky.
        ep = self._edge_piece.astype(np.int32)
        self._glint = ((ep*61 + self._edge_start.astype(np.int32)*43 + ep*ep*7) % 139)/139.


    def mesh(self, index: int) -> np.ndarray:
        if not 0 <= index < self.frames:
            raise IndexError(index)
        rows: list[np.ndarray] = []
        retained_colour = np.array((0.17, 0.27, 0.31), dtype=np.float64)
        free_colour = np.array((0.26, 0.39, 0.44), dtype=np.float64)
        crack_colour = np.array((0.72, 0.86, 0.90), dtype=np.float64)

        laminated = self._data["laminated_vertices_world"][index].astype(np.float64)
        for panel in range(len(laminated)):
            rows.extend(triangle_rows(laminated[panel], self._laminated_faces, retained_colour, TAG_RETAINED_GLASS))
            panel_normal = np.cross(
                laminated[panel, 1] - laminated[panel, 0],
                laminated[panel, 2] - laminated[panel, 0],
            )
            panel_normal /= max(float(np.linalg.norm(panel_normal)), 1.0e-9)
            segments = self._data["laminated_crack_segments_world"][index, panel]
            alpha = self._data["laminated_crack_alpha"][index, panel]
            visible = alpha > 0.02
            if np.any(visible):
                rows.extend(
                    strip_rows_batch(
                        segments[visible, 0],
                        segments[visible, 1],
                        np.repeat(panel_normal[None, :], np.count_nonzero(visible), axis=0),
                        0.0012 + 0.0011 * alpha[visible],
                        crack_colour,
                    )
                )

        piece_vertices = self._data["side_piece_vertices_world"][index]
        state = self._data["side_piece_state"][index]
        crack = self._data["side_piece_crack"][index]
        piece_panel = self._data["side_piece_panel"]
        intact_panel = np.asarray(
            [
                np.all(state[piece_panel == panel] == 1)

                for panel in range(2, 6)
            ],
            dtype=bool,
        )
        intact_vertices = self._data["side_intact_vertices_world"][index]
        intact_faces = self._data["side_intact_faces"]
        for panel in range(4):
            if intact_panel[panel]:
                rows.extend(
                    triangle_rows(
                        intact_vertices[panel].astype(np.float64),
                        intact_faces,
                        retained_colour,
                        TAG_RETAINED_GLASS,
                    )
                )

        face_piece_all = self._face_piece
        face_keep = ~intact_panel[piece_panel[face_piece_all] - 2]
        face_keep &= (state[face_piece_all] == 2) | self._face_surface
        face_piece_all = face_piece_all[face_keep]
        face_local_all = self._face_local[face_keep]
        triangles = piece_vertices[face_piece_all[:, None], face_local_all].astype(np.float64)
        normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        lengths = np.linalg.norm(normals, axis=1)
        valid = lengths >= 1.0e-10
        triangles = triangles[valid]
        face_piece = face_piece_all[valid]
        normals = normals[valid] / lengths[valid, None]
        tags = np.where(state[face_piece] == 2, TAG_FREE_GLASS, TAG_RETAINED_GLASS)
        colours = np.where((state[face_piece] == 2)[:, None], free_colour, retained_colour)
        values = np.concatenate(
            (
                triangles,
                np.repeat(normals[:, None, :], 3, axis=1),
                np.repeat(colours[:, None, :], 3, axis=1),
                np.repeat(tags[:, None, None], 3, axis=1),
            ),
            axis=2,
        )
        rows.append(values.reshape(-1, 10))

        edge_visible = (
            (state[self._edge_piece] == 1)
            & (crack[self._edge_piece] > 0.12)
            & (self._glint < np.where(intact_panel[piece_panel[self._edge_piece] - 2],
                                         0.095, 0.85) * crack[self._edge_piece])
        )
        if np.any(edge_visible):
            edge_piece = self._edge_piece[edge_visible]
            start = piece_vertices[edge_piece, self._edge_start[edge_visible]].astype(np.float64)
            end = piece_vertices[edge_piece, self._edge_end[edge_visible]].astype(np.float64)
            first = piece_vertices[edge_piece, 0].astype(np.float64)
            second = piece_vertices[edge_piece, 1].astype(np.float64)
            third = piece_vertices[edge_piece, 2].astype(np.float64)
            surface_normal = np.cross(second - first, third - first)
            surface_normal /= np.maximum(np.linalg.norm(surface_normal, axis=1, keepdims=True), 1.0e-9)
            rows.extend(
                strip_rows_batch(
                    start,
                    end,
                    surface_normal,
                    0.00034 + 0.00111 * self._glint[edge_visible] * crack[edge_piece],
                    crack_colour,
                )
            )

        if not rows:
            return np.empty((0, 10), dtype=np.float32)
        result = np.concatenate(rows, axis=0).astype(np.float32)
        if result.shape[1] != 10 or len(result) % 3:
            raise AssertionError("renderer mesh contract violated")
        return result

    def close(self) -> None:
        self._data.clear()

    def __enter__(self) -> "Glass":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


if __name__ == "__main__":
    track_root = HERE = Path(__file__).resolve().parents[1]
    with Glass(track_root) as glass:
        value = glass.mesh(min(1293, glass.frames - 1))
        print(value.shape, value.dtype, sorted(set(value[:, 9].tolist())))
