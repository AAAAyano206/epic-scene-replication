"""Render the G37 asset visibility and view-angle buffer at 24 Hz."""
from __future__ import annotations

from pathlib import Path
import importlib.util
import sys
from unittest.mock import patch

import numpy as np

from asset import Q, ROOT, body_without_generic_floor, load_g33, ncac_hardware


def main() -> None:
    module = load_g33()
    base, _ = module.assembly()
    asset, _, _ = ncac_hardware()
    base_triangles = base.reshape(-1, 3, base.shape[1])
    base = base_triangles[base_triangles[:, :, 1].mean(1) < -1.58].reshape(-1, base.shape[1])
    base[:, -1] = 0.319
    asset[:, -1] = 0.177

    def combined():
        value = np.vstack((base, asset)).astype("f4")
        return value, np.arange(len(value), dtype="u4")

    module.props.cradle = combined
    filtered_body, _ = body_without_generic_floor(module)
    module.render.body.load_body = lambda: filtered_body
    original = Path.read_text

    def shader(path: Path, *args, **kwargs):
        text = original(path, *args, **kwargs)
        if path.name != "scene.frag":
            return text
        source = "geom=vec4(float(tag)/255.,(glass+2.)*.25,clamp(length(pos-eye)/65.,0.,1.),1.);"
        target = "geom=vec4(nv,abs(mat.w-.177)<.001?1.:0.,clamp(length(pos-eye)/65.,0.,1.),1.);"
        if source not in text:
            raise ValueError("fragment output changed")
        return text.replace(source, target)

    with patch.object(Path, "read_text", shader):
        scene = module.render.Scene("support", np.load(module.B / "evidence/light.npy"))
    masks = []
    angles = []
    for tick in range(480):
        _, geom = scene.frame(tick)
        if tick % 5 == 0:
            masks.append(geom[:, :, 1] > 127)
            angles.append(geom[:, :, 0])
    mask = np.asarray(masks, np.uint8)
    view_angle = np.asarray(angles, np.uint8)
    material = mask.copy()
    np.savez_compressed(Q / "evidence/asset-buffer.npz", mask=mask, material=material, view_angle=view_angle)
    print(mask.shape, int(mask.sum()), int(mask.max()), int(view_angle[mask > 0].min()), int(view_angle[mask > 0].max()))


if __name__ == "__main__":
    main()
