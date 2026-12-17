#!/usr/bin/env python3
"""Validate thin-sheet controls and shader integration without a GPU context."""
from pathlib import Path
import json
import hashlib
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "scene"))
from metal import patch_fragment, patch_vertex  # noqa: E402


def main() -> None:
    state = np.load(HERE / "metal-state.npz", allow_pickle=False)
    a, b = state["metal_a"], state["metal_b"]
    assert a.shape == b.shape == (2150, 4)
    assert np.all(np.diff(a, axis=0) >= -1.0e-7)
    assert a[:100].max() == 0.0 and a[-1, 2] > 0.095 and a[-1, 3] > 0.055
    vertex = patch_vertex((ROOT / "scene" / "port.vert").read_text())
    fragment = patch_fragment((ROOT / "scene" / "port.frag").read_text())
    # Verify both times and two tangent samples, including the painted stripe.
    for term in ("v=thinSheet(v,metalA)", "p=thinSheet(p,oldMetalA)",
                 "thinSheet(coord+.009*t,metalA)", "thinSheet(coord+.009*cross(n,t),metalA)",
                 "mode==1&&car==0&&int(tag+.5)<=1", "n=normalize(cross(a,b))"):
        assert vertex.count(term) == 1, term
    assert np.all(a[:1211,1:3] == 0)
    assert float(a[1112,3]) < .0219 and float(a[-1,3]) > .045
    assert "metalA" in vertex and "metalB" in fragment
    report = json.loads((HERE / "validation.json").read_text())
    assert report["output_sha256"] == hashlib.sha256((HERE/"metal-state.npz").read_bytes()).hexdigest()
    assert report["motion_sha256"] == hashlib.sha256((ROOT/"physics/motion.npz").read_bytes()).hexdigest()
    print({"frames": len(a), "final_m": a[-1].tolist(), "shader_hooks": True})


if __name__ == "__main__":
    main()
