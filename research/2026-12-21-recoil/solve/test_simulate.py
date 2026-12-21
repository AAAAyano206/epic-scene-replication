import numpy as np

import simulate


def test_smooth_has_flat_endpoints():
    assert simulate.smooth(1.0, 2.0, 0.0) == 0.0
    assert simulate.smooth(1.0, 2.0, 3.0) == 1.0
    assert np.isclose(simulate.smooth(1.0, 2.0, 1.5), .5)


def test_model_loads_and_has_all_dynamic_bodies():
    model = simulate.mujoco.MjModel.from_xml_string(simulate.model_xml())
    for name in simulate.NAMES:
        assert simulate.mujoco.mj_name2id(
            model, simulate.mujoco.mjtObj.mjOBJ_BODY, name) > 0
