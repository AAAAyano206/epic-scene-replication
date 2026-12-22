"""Occlusion-aware structural feedback for the second RSI generation.

This module changes the conditioning representation.  It does not edit decoded
video frames.  Mesh visibility decides whether an image-space observation may
alter a persistent 3-D landmark.  Forward/backward flow agreement supplies a
second, independent confidence term.  A group translation is retained when
individual landmarks are uncertain, which keeps a rear panel or roof rail from
being pulled apart by one unreliable observation.
"""

from __future__ import annotations

from pathlib import Path

import cv2 as cv
import numpy as np

from fields import D

cv.setNumThreads(1)

GROUPS = {
    "wheel": np.arange(0, 4),
    "rear": np.arange(4, 8),
    "roof": np.arange(8, 22),
    "damage": np.arange(22, 29),
}


def _sample(field: np.ndarray, points: np.ndarray) -> np.ndarray:
    coordinates = ((points - 0.25) / 6).astype("f").reshape(1, -1, 2)
    return cv.remap(
        field,
        coordinates,
        None,
        cv.INTER_LINEAR,
        borderMode=cv.BORDER_REPLICATE,
    )[0]


def _splat(
    grid: np.ndarray,
    points: np.ndarray,
    values: np.ndarray,
    weights: np.ndarray,
    radii: tuple[float, float],
) -> tuple[np.ndarray, np.ndarray]:
    distance = (grid[:, :, None] - points) / np.asarray(radii)
    kernel = np.exp(-0.5 * np.square(distance).sum(-1)) * weights
    mass = kernel.sum(-1, keepdims=True)
    vector = np.einsum("hwp,pc->hwc", kernel, values) / np.maximum(mass, 1e-6)
    confidence = 1.0 - np.exp(-mass)
    return vector, confidence


def _latent_frame(index: int) -> int:
    return int(np.clip(round(index * 17 / 5), 0, 94))


def revise(a, y, target, raw, prior, flow):
    """Return a revised target field and update trusted feedback in ``a``.

    ``target`` is the registered 3-D projection at delivery rate.  The function
    intentionally ignores acceptance scores as geometry.  Scores only scale the
    already diagnosed object groups.  Visibility and optical-flow consistency
    decide whether a new observation can influence the next generation.
    """

    occlusion_path = D / "geometry" / "occlusion.npz"
    with np.load(occlusion_path, allow_pickle=False) as archive:
        visibility = archive["score"].astype(float)
        edge_visibility = archive["edge_score"].astype(float)
        wheel_visibility = np.clip(
            archive["wheel_edge_visible_fraction"].astype(float) / 0.35,
            0,
            1,
        )

    with np.load(flow, allow_pickle=False) as archive:
        dense_flow = archive["grid"].astype("f") / 32

    if target.shape != (96, 29, 2):
        raise ValueError(f"unexpected target shape {target.shape}")
    if dense_flow.shape != (95, 2, 104, 224, 2):
        raise ValueError(f"unexpected flow shape {dense_flow.shape}")

    severity = {
        problem["code"]: float(problem["severity"]) / 100
        for problem in raw["ranked_problems"]
    }
    group_scale = {
        "wheel": severity["wheel_structure_continuity"],
        "rear": severity["rear_identity_continuity"],
        "roof": severity["roof_contact_readability"],
        "damage": severity["old_damage_continuity"],
    }

    yy, xx = np.mgrid[:48, :84]
    grid = np.stack([xx * 16 + 7.5, yy * 16 + 7.5 - 72], -1)
    feedback = np.zeros_like(a["error"], dtype=float)
    trusted = np.zeros_like(a["confidence"], dtype=float)
    structure = np.zeros_like(a["confidence"], dtype=float)

    # Edge evidence represents whether the projected structure itself is
    # visible.  It complements point visibility around thin roof rails.
    edge_support = edge_visibility.mean(1)

    for latent_index in range(7, 28):
        frame = _latent_frame(latent_index)
        points = target[frame]
        observed = _sample(dense_flow[frame, 0], points)
        reverse = _sample(dense_flow[frame, 1], points + observed)
        fb_confidence = np.exp(-np.linalg.norm(observed + reverse, axis=1) / 2.5)
        desired = target[frame + 1] - points
        mismatch = np.clip(desired - observed, -14, 14)

        frame_feedback = np.zeros((48, 84, 2), dtype=float)
        frame_trust = np.zeros((48, 84, 1), dtype=float)
        frame_structure = np.zeros((48, 84, 1), dtype=float)

        for name, indices in GROUPS.items():
            mesh_confidence = visibility[frame, indices].copy()
            if name == "wheel":
                mesh_confidence = np.minimum(
                    mesh_confidence, wheel_visibility[frame, indices]
                )
            confidence = mesh_confidence * fb_confidence[indices]

            # Preserve group topology under partial visibility.  The common
            # correction is estimated only from trusted points.  Local residual
            # correction is admitted gradually and remains zero for hidden
            # landmarks.
            normalizer = max(float(confidence.sum()), 1e-6)
            common = (mismatch[indices] * confidence[:, None]).sum(0) / normalizer
            local = common + 0.35 * confidence[:, None] * (
                mismatch[indices] - common
            )
            local = np.clip(local, -12, 12)

            radii = (54.0, 43.0)
            if name == "rear":
                radii = (67.0, 39.0)
            elif name == "roof":
                radii = (61.0, 38.0)

            vector, mask = _splat(
                grid,
                points[indices],
                local,
                confidence,
                radii,
            )
            scale = group_scale[name]
            frame_feedback += vector * mask * scale
            frame_trust = np.maximum(frame_trust, mask * confidence.mean())
            frame_structure = np.maximum(
                frame_structure,
                mask * mesh_confidence.mean() * edge_support[frame],
            )

        feedback[latent_index] = frame_feedback
        trusted[latent_index] = frame_trust
        structure[latent_index] = frame_structure

    # Remove the prior appearance error even where the new observation has zero support.
    # Only the purely geometric prior may survive there.
    a["error"] = (
        feedback * np.sqrt(trusted)
    ).astype("f")
    a["confidence"] = np.clip(
        a["confidence"] * (0.55 + 0.45 * structure), 0, 1
    ).astype("f")
    a["reveal"] = np.clip(
        np.maximum(a["reveal"], 1 - structure) * (1 - 0.35 * trusted), 0, 1
    ).astype("f")

    # This is a different representation, rather than a coefficient tweak.
    # It introduces an occlusion-aware topology term and limits image feedback
    # to pixels supported by both mesh visibility and flow consistency.
    a["trust"] = trusted.astype("f")
    a["structure"] = structure.astype("f")
    revised = y * (0.68 + 0.32 * structure)
    revised += a["error"] * (0.50 + 0.50 * structure)
    revised -= a["motion"] * trusted * a["contact"] * 0.25

    if not np.isfinite(revised).all():
        raise ValueError("revision produced non-finite values")
    if float(trusted.max()) <= 0 or float(structure.max()) <= 0:
        raise ValueError("revision has no trusted structural support")
    return revised.astype("f")
