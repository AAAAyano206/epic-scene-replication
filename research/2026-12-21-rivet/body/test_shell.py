#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("rivet_shell", HERE / "shell.py")
assert spec and spec.loader
shell = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shell)


def test_cache_and_layout() -> None:
    addition, report = shell.load_or_build()
    assert addition.ndim == 2 and addition.shape[1] == 16
    assert len(addition) == report["vertices"]
    assert report["triangles"] == len(addition) // 3
    assert report["nonfinite"] == 0
    assert set(report["groups"]) == {"door", "glass", "pillar", "rocker", "roof"}
    assert report["groups"]["pillar"] > report["groups"]["door"]


def test_apply_preserves_source() -> None:
    base = np.arange(7 * 16, dtype=np.float32).reshape(7, 16)
    result = shell.apply(base, {"unused": True})
    np.testing.assert_array_equal(result[: len(base)], base)
    assert len(result) > len(base)
    assert np.all(result[len(base) :, 6] == 0.0)
    assert np.all(result[len(base) :, 7] == -2.0)


def test_cached_report_round_trip() -> None:
    _, first = shell.load_or_build()
    _, second = shell.load_or_build()
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)


if __name__ == "__main__":
    tests = [test_cache_and_layout, test_apply_preserves_source, test_cached_report_round_trip]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
