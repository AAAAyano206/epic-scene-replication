from pathlib import Path
import importlib.util

import numpy as np


HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("slipway_mechanics", HERE / "build.py")
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


def test_cable_endpoint_force_pair_is_closed():
    state = np.zeros((3, 13, 11), dtype=float)
    state[:, 0, :3] = (-2.7, 10.0, 0.0)
    state[:, 1, :3] = (2.7, 10.0, 0.0)
    state[:, 2, :3] = (0.0, 3.0, 1.4)
    rotation = np.repeat(np.eye(3)[None, None], 3 * 13, axis=0).reshape(3, 13, 3, 3)
    tension = np.full((3, 2), 40_000.0)
    distance = np.full((3, 2), 5.8)
    result = MODULE._cables(state, rotation, tension, distance)
    pair = result["cable_endpoint_force_world"].sum(axis=2)
    np.testing.assert_allclose(pair, 0.0, atol=1e-5)
    np.testing.assert_allclose(
        result["cable_nodes_world"][:, 0, 0], np.repeat([[1.22, 4.53, 1.95]], 3, axis=0)
    )
    np.testing.assert_allclose(
        result["cable_nodes_world"][:, 0, -1], np.repeat([[-3.37, 7.12, 0.55]], 3, axis=0)
    )


def test_tyre_load_is_bounded_and_nonnegative():
    state = np.zeros((4, 13, 11), dtype=float)
    rotation = np.repeat(np.eye(3)[None, None], 4 * 13, axis=0).reshape(4, 13, 3, 3)
    result = MODULE._tyres(state, rotation)
    assert result["tyre_compression_m"].max() <= MODULE.MAX_TYRE_COMPRESSION_M
    assert result["tyre_normal_load_n"].min() >= 0.0


def test_internal_biw_fits_bonnet_and_wheel_envelope():
    driver_spec = importlib.util.spec_from_file_location("slipway_driver", HERE / "driver.py")
    driver = importlib.util.module_from_spec(driver_spec)
    assert driver_spec.loader is not None
    import sys
    sys.modules[driver_spec.name] = driver
    driver_spec.loader.exec_module(driver)
    nodes = np.array([
        (-0.94, -2.34, 1.54), (0.94, 2.34, 1.54),
        (-0.94, -1.46, 0.27), (0.94, 1.46, 0.27),
        (0.94, 0.0, 1.54),
    ])
    mapped = driver.MechanicsDriver._internal_biw(nodes)
    assert np.max(np.abs(mapped[:, 0])) <= 0.583
    assert np.max(mapped[:2, 2]) <= 0.71
    assert np.max(np.abs(mapped[2:4, 0])) <= 0.49
    assert mapped[4, 2] <= 1.38
