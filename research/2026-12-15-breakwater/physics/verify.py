"""Validate the breakwater impact contract and saved samples."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("breakwater_impact", HERE / "solve.py")
module = importlib.util.module_from_spec(spec)
assert spec.loader
sys.modules[spec.name] = module
spec.loader.exec_module(module)


def main() -> None:
    fresh = module.solve()
    saved = np.load(HERE / "impact-high.npz")
    assert set(saved.files) == set(fresh)
    for key, expected in fresh.items():
        actual = saved[key]
        assert actual.shape == expected.shape, (key, actual.shape, expected.shape)
        assert actual.dtype == expected.dtype, (key, actual.dtype, expected.dtype)
        if actual.dtype.kind in "f":
            assert np.array_equal(actual, expected, equal_nan=True), key
        else:
            assert np.array_equal(actual, expected), key

    contract = json.loads((HERE / "contract.json").read_text())
    assert contract["schema"] == "breakwater-offset-impact-v1"
    assert contract["solve_rate_hz"] == module.SOLVE_HZ
    assert contract["vehicle_order"] == list(module.VEHICLES)
    assert contract["wheel_order"] == list(module.WHEELS)
    for key, description in contract["arrays"].items():
        assert description["shape"] == list(fresh[key].shape), key
        assert description["dtype"] == str(fresh[key].dtype), key

    for rate, expected_count in ((96, 337), (24, 85)):
        artifact = np.load(HERE / f"impact-{rate}.npz")
        reference = module.sample(fresh, rate)
        assert len(artifact["time"]) == expected_count
        for key in artifact.files:
            if artifact[key].dtype.kind in "f":
                assert np.array_equal(artifact[key], reference[key], equal_nan=True), (rate, key)
            else:
                assert np.array_equal(artifact[key], reference[key]), (rate, key)

    report = json.loads((HERE / "validation.json").read_text())
    assert all(report["acceptance"].values()), report["acceptance"]
    assert report["energy_and_balance"]["relative_energy_residual"] < 0.03
    assert report["energy_and_balance"]["relative_linear_momentum_drift"] < 2e-5
    assert report["deformation"]["total_residual_crush_m"] > 0.18
    assert report["deformation"]["broken_members"] >= 2
    print(
        json.dumps(
            {
                "verified_arrays": len(fresh),
                "high_rate_samples": len(fresh["time"]),
                "sample_counts": {"96_hz": 337, "24_hz": 85},
                "acceptance": report["acceptance"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
