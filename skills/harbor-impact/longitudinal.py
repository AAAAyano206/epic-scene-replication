"""Measure how far a shell can move along the road before the first triangle hit.

These local one-axis contact probes use two measured positions as the bracket.
On this take the first transition is single-valued over the search interval.
None means no bracket; do not treat the interval as a measured distance.
"""

import argparse
import json
import bpy
import numpy as np
from sequence import LOG, OUT
from panel_check import triangles, measure


def translated(group, shift):
    d = np.asarray([0, shift, 0], dtype="f")
    return [(n, m, p + d, lo + d, hi + d) for n, m, p, lo, hi in group]


def calculate(a, b):
    hits = measure(a, b)
    if hits:
        low, high = -0.24, 0.0
        if measure(translated(a, low), b):
            return None, hits
    else:
        low, high = 0.0, 0.42
        if not measure(translated(a, high), b):
            return None, {}
    for _ in range(10):
        u = (low + high) * 0.5
        if measure(translated(a, u), b):
            high = u
        else:
            low = u
    return round(low, 5), hits


def report(initial):
    bpy.ops.wm.open_mainfile(
        filepath=str(OUT / ("breakaway.blend" if initial else "breakaway-final.blend"))
    )
    s = bpy.context.scene
    result = {}
    for f in [*range(136, 154), *range(185, 192)]:
        s.frame_set(f + 1)
        g = bpy.context.evaluated_depsgraph_get()
        d = {
            k: triangles(bpy.data.objects["Drive." + k], g)
            for k in (["black", "silver", "bus"] if f < 160 else ["amber", "black"])
        }
        for a, b in (
            [("black", "silver"), ("silver", "bus")]
            if f < 160
            else [("amber", "black")]
        ):
            if b == "bus" and f < 143:
                continue
            value, parts = calculate(d[a], d[b])
            k = "%03d %s %s" % (f, a, b)
            print(k, value, list(parts.keys())[:2], flush=True)
            result[k] = dict(shift=value, hits=parts)
    name = "longitudinal-before.json" if initial else "longitudinal-final.json"
    (LOG / name).write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--initial", action="store_true")
    report(p.parse_args().initial)
