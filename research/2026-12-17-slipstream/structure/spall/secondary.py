"""Deterministic, budgeted secondary breakup for rendered tempered-glass grains.

The primary carrier and aperture state remain in ``glass-120hz.npz``.  This
module subdivides a bounded subset of already-small render grains.  Subdivision
exists from first visibility, so a later hard-surface contact changes motion but
does not add topology or create a one-frame temporal-history discontinuity.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class SecondaryStats:
    candidates: int
    selected: int
    minimum_impact_speed_m_s: float
    mean_selected_impact_speed_m_s: float
    maximum_added_vertices: int


class SecondaryBreakup:
    """Split selected triangular grains into three conserved-area children."""

    def __init__(self, departure: np.ndarray, landing: np.ndarray, fps: int) -> None:
        self.fps = int(fps)
        count = len(departure)
        identity = np.arange(count, dtype=np.uint64)
        impact_speed = np.abs(departure[:, 2].astype(np.float64) - 9.81 * landing)

        # Knuth-style integer scrambling gives stable material identities.  The
        # probability rises with normal impact speed and is capped to preserve
        # the 310,000-vertex renderer allocation.
        random = ((identity * 2654435761 + 1013904223) % 4294967291) / 4294967291.0
        probability = np.clip(0.08 + 0.15 * (impact_speed - 2.5) / 4.5, 0.0, 0.23)
        self.selected = (impact_speed > 2.5) & (random < probability)
        self.impact_speed = impact_speed
        self.delay = 1 + ((identity * 17 + 3) % 4).astype(np.int16)

        angle = ((identity * 73 + 19) % 4093) * (2.0 * np.pi / 4093.0)
        speed = np.clip(0.055 + 0.036 * (impact_speed - 2.5), 0.055, 0.24)
        self.direction = np.column_stack((np.cos(angle), np.sin(angle)))
        self.separation_speed = speed
        self.hop_speed = np.clip(0.012 + 0.018 * (impact_speed - 2.5), 0.012, 0.095)
        self.spin = 5.0 + ((identity * 29 + 7) % 101) / 101.0 * 13.0

        chosen = impact_speed[self.selected]
        self.stats = SecondaryStats(
            candidates=count,
            selected=int(self.selected.sum()),
            minimum_impact_speed_m_s=float(chosen.min(initial=np.inf)),
            mean_selected_impact_speed_m_s=float(chosen.mean()) if len(chosen) else 0.0,
            maximum_added_vertices=int(self.selected.sum()) * 12,
        )

    def expand(
        self,
        fragments: np.ndarray,
        micro_identity: np.ndarray,
        elapsed: np.ndarray,
        landing: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Return child triangles, source-row mapping and post-impact flags.

        Non-selected grains pass through once.  Selected grains always produce
        three child triangles whose union exactly covers their parent before
        secondary contact.  After the delayed contact, their centroids separate
        tangentially and make one short, damped hop.
        """
        chosen = self.selected[micro_identity]
        if not np.any(chosen):
            return fragments, np.arange(len(fragments), dtype=np.int64), chosen

        keep = np.flatnonzero(~chosen)
        split = np.flatnonzero(chosen)
        source = fragments[split]
        centre = source.mean(axis=1)
        children = np.stack(
            (
                np.stack((source[:, 0], source[:, 1], centre), axis=1),
                np.stack((source[:, 1], source[:, 2], centre), axis=1),
                np.stack((source[:, 2], source[:, 0], centre), axis=1),
            ),
            axis=1,
        )

        identities = micro_identity[split]
        onset = landing[split] + self.delay[identities].astype(np.float64) / self.fps
        after = np.maximum(elapsed[split] - onset, 0.0)
        active = after > 0.0
        child_number = np.arange(3, dtype=np.float64)[None, :]

        # Three directions are 120 degrees apart.  The exponential integral is
        # finite, so fragments settle instead of drifting indefinitely.
        base_angle = np.arctan2(self.direction[identities, 1], self.direction[identities, 0])
        child_angle = base_angle[:, None] + child_number * (2.0 * np.pi / 3.0)
        slip = (1.0 - np.exp(-7.5 * after)) / 7.5
        distance = self.separation_speed[identities] * slip
        offset = np.zeros((len(split), 3, 3), dtype=np.float64)
        offset[:, :, 0] = np.cos(child_angle) * distance[:, None]
        offset[:, :, 1] = np.sin(child_angle) * distance[:, None]
        hop = np.maximum(
            0.0,
            self.hop_speed[identities] * after - 4.905 * after * after,
        )
        offset[:, :, 2] = hop[:, None]

        # Add a small in-plane rotation about each child centroid.  Rotation is
        # zero at the split instant and remains continuous thereafter.
        child_centres = children.mean(axis=2)
        relative = children - child_centres[:, :, None, :]
        phase = self.spin[identities, None] * after[:, None] * (1.0 + 0.17 * child_number)
        cosine = np.cos(phase)[:, :, None]
        sine = np.sin(phase)[:, :, None]
        x = relative[..., 0].copy()
        y = relative[..., 1].copy()
        relative[..., 0] = x * cosine - y * sine
        relative[..., 1] = x * sine + y * cosine
        children = child_centres[:, :, None, :] + relative + offset[:, :, None, :]

        output = np.concatenate((fragments[keep], children.reshape(-1, 3, 3)), axis=0)
        mapping = np.concatenate((keep, np.repeat(split, 3)))
        active_output = np.concatenate(
            (np.zeros(len(keep), dtype=bool), np.repeat(active, 3))
        )
        return output, mapping, active_output
