#!/usr/bin/env python3
"""Reference-object fixed-light witness: both invert branches use one fixed light vector."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import torch

import invert

_REFERENCE = None


def _group_tolerance(argv):
    for i, token in enumerate(argv):
        if token.startswith("--group-tol-deg="):
            return float(token.split("=", 1)[1])
        if token == "--group-tol-deg":
            return float(argv[i + 1])
    return 0.25


def _load_reference(calibrator, input_path, group_tol):
    global _REFERENCE
    with np.load(calibrator, allow_pickle=False) as data:
        if set(data.files) != {"wi", "recovered_intensity"}:
            raise ValueError("calibrator must contain only wi and recovered_intensity")
        cal_wi = invert._sanitize_directions(data["wi"], "calibrator wi")
        values = np.asarray(data["recovered_intensity"], dtype=np.float64)
    with np.load(input_path, allow_pickle=False) as data:
        input_wi = invert._sanitize_directions(data["wi"], "input wi")
    if cal_wi.shape != input_wi.shape or not np.allclose(cal_wi, input_wi, rtol=0.0, atol=1e-6):
        raise ValueError("calibrator wi is not in the same row order as input wi")
    light_ids, centres = invert.direction_groups(input_wi, group_tol)
    if values.ndim == 2 and values.shape[1] == 1:
        values = values[:, 0]
    if values.ndim != 1:
        raise ValueError("recovered_intensity must be one-dimensional per row or light")
    if values.shape[0] == light_ids.size:
        reference = np.empty(centres.shape[0], dtype=np.float64)
        for light in range(reference.size):
            rows = values[light_ids == light]
            if not np.allclose(rows, rows[0], rtol=1e-6, atol=0.0):
                raise ValueError("per-row reference intensity is not constant within a light")
            reference[light] = rows[0]
    elif values.shape[0] == centres.shape[0]:
        reference = values.copy()
    else:
        raise ValueError("recovered_intensity length matches neither input rows nor lights")
    if not np.isfinite(reference).all() or np.any(reference <= 0.0):
        raise ValueError("reference light values must be finite and positive")
    _REFERENCE = reference
    return hashlib.sha256(Path(calibrator).read_bytes()).hexdigest()


class FixedLogIntensities(invert.LogIntensities):
    """Original gauge/buffers, but the non-anchor raw log intensities are reference values."""

    def __init__(self, n_lights, anchor, initial):
        super().__init__(n_lights, anchor, initial)
        if _REFERENCE is None or _REFERENCE.shape != (self.n_lights,):
            raise ValueError("reference light vector does not match the detected lights")
        relative = torch.as_tensor(
            np.log(_REFERENCE / _REFERENCE[self.anchor]),
            dtype=self.raw.dtype,
            device=self.raw.device,
        )
        with torch.no_grad():
            self.raw.copy_(relative[self.anchor_mask.to(self.raw.device)])
        self.raw.requires_grad_(False)


def main():
    argv = sys.argv[1:]
    if len(argv) < 3:
        raise SystemExit("usage: witness.py CALIBRATOR INPUT OUTPUT [invert options]")
    calibrator, input_path, output = argv[:3]
    pass_through = argv[3:]
    digest = _load_reference(calibrator, input_path, _group_tolerance(pass_through))
    invert.LogIntensities = FixedLogIntensities
    invert.main([input_path, output, *pass_through])
    metrics_path = Path(output) / "metrics.json"
    with open(metrics_path, encoding="utf-8") as handle:
        metrics = json.load(handle)
    metrics["reference_object_fixed_light_witness"] = {
        "mode": "reference_object_fixed_light",
        "declaration": (
            "Reference-object fixed-light mode: both the primary neural-residual branch and "
            "the separate GGX-only branch used the same frozen relative per-light intensities "
            "from an independent fit on a different reference material. Only the "
            "LogIntensities constructor was specialized; all fitting calls and the original "
            "invert.main() were retained. No ground-truth data was read from the calibrator."
        ),
        "reference_file_sha256": digest,
        "calibrator_keys": ["wi", "recovered_intensity"],
        "wi_order_matches_input": True,
        "intensities_frozen": True,
        "applies_to": ["primary_neural_corrected", "ggx_only_ablation_refit"],
    }
    with open(metrics_path, "w", encoding="utf-8") as handle:
        json.dump(metrics, handle, indent=2, allow_nan=False)
        handle.write("\n")


if __name__ == "__main__":
    main()
