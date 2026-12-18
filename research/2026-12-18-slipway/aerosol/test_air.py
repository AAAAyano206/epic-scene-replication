from pathlib import Path
from time import perf_counter

import cv2
import numpy as np

from air import Air


ROOT = Path(__file__).resolve().parents[3]


def main() -> None:
    air = Air(ROOT / ".runtime/slipway/camera.npz",
              ROOT / ".runtime/harbor/bend10/physics")
    image = cv2.imread(str(ROOT / ".runtime/slipway/survey/6785.jpg"))
    assert image is not None
    depth_file = ROOT / ".runtime/slipway/survey/depth/z6785.png"
    raw_depth = cv2.imread(str(depth_file), cv2.IMREAD_UNCHANGED)
    depth = (raw_depth.astype(np.float32) * (650.0 / 65535.0)
             if raw_depth is not None else np.full(image.shape[:2], np.inf, dtype=np.float32))
    before = image.copy()
    start = perf_counter()
    output = None
    for frame in (6778, 6785, 6792, 7059, 7069, 7079):
        # Survey depth is only used at its matching frame.  Other times test the
        # projection and timing without inventing a mismatched occluder.
        z = depth if frame == 6785 else np.full(image.shape[:2], np.inf, dtype=np.float32)
        output = air.apply(frame, image, z)
        assert output.shape == image.shape and output.dtype == np.uint8
    elapsed = (perf_counter() - start) / 6
    assert output is not None and np.any(output != before)
    assert air.last_stats["sparks"] > 0 and air.last_stats["glass"] > 0
    assert elapsed < 0.1, elapsed
    # A one-metre foreground surface must reject almost all distant particles.
    air.apply(7069, image, np.ones(image.shape[:2], dtype=np.float32))
    assert air.last_stats["occluded"] > 0
    print({"seconds_per_frame": elapsed, "last": air.last_stats})


if __name__ == "__main__":
    main()
