#!/usr/bin/env python3
"""Build explicit signed-roll geometry maps and QWERTY-style warp plans for G49.

Run from the repository root on the local Mac with the existing headless GL
runtime:
    .runtime/gl/bin/python research/2026-12-24-g49/tools/geometry_maps.py

Inputs are project-owned assets only:
  * research/2026-12-17-switchyard/vehicles/assets/sedan.glb (CC0 Tevy sedan)
  * research/2026-12-23-spindle/free/evidence/states.csv (G44 120 Hz rigid pose)
  * research/2026-12-23-rebar/programs/{body,props,dolly,lens,render}.py

The reversed arm changes ONLY the sign of the roll angle about the vehicle's
local longitudinal (y) axis; camera, road, vault, translation, timing, mesh and
deformation state are identical.  No horizontal image mirror is used.

Outputs (artifacts/):
  geometry-correct.npz   token-grid owner/surface-class/range, wheel/roll-center
                         trajectories, per-frame raw metadata
  geometry-reversed.npz  same for the counterfactual roll-sign arm
  warp-correct.npz       per-latent-cell query-warp source/destination indices
  warp-reversed.npz      same for the reversed arm
  geometry-*.json        human-readable metadata and source hashes
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
G49 = Path(__file__).resolve().parents[1]
PROGRAMS = ROOT / "research/2026-12-23-rebar/programs"
ART = G49 / "artifacts"
EVID = G49 / "evidence"
STATES_PATH = ROOT / "research/2026-12-23-spindle/free/evidence/states.csv"
SUPPORT = ROOT / ".runtime/rebar/support"

RAW_H, RAW_W = 624, 1344
PAD_TOP = 72
TOK_H, TOK_W = 24, 42
LATENT_T = 32
FRAMES = 96
TICKS_PER_FRAME = 5
RANGE_MAX_M = 65.0
SURFACE_CLASS = {0: 0, 64: 1, 128: 2, 191: 3}  # wheel, door/trim, body/roof/underbody, glass
SURFACE_NAMES = ["wheel_rubber", "door_trim_paint", "body_roof_underbody_paint", "glass"]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def quat_to_mat(q: np.ndarray) -> np.ndarray:
    w, x, y, z = q
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ],
        dtype=np.float64,
    )


def mat_to_quat(R: np.ndarray) -> np.ndarray:
    tr = float(np.trace(R))
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        w = 0.25 * s
        x = (R[2, 1] - R[1, 2]) / s
        y = (R[0, 2] - R[2, 0]) / s
        z = (R[1, 0] - R[0, 1]) / s
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = math.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2
        w = (R[2, 1] - R[1, 2]) / s
        x = 0.25 * s
        y = (R[0, 1] + R[1, 0]) / s
        z = (R[0, 2] + R[2, 0]) / s
    elif R[1, 1] > R[2, 2]:
        s = math.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2
        w = (R[0, 2] - R[2, 0]) / s
        x = (R[0, 1] + R[1, 0]) / s
        y = 0.25 * s
        z = (R[1, 2] + R[2, 1]) / s
    else:
        s = math.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2
        w = (R[1, 0] - R[0, 1]) / s
        x = (R[0, 2] + R[2, 0]) / s
        y = (R[1, 2] + R[2, 1]) / s
        z = 0.25 * s
    q = np.array([w, x, y, z], dtype=np.float64)
    return q / np.linalg.norm(q)


def rot_y(phi: float) -> np.ndarray:
    c, s = math.cos(phi), math.sin(phi)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype=np.float64)


def make_reversed_states(states: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Negate roll about local y while preserving heading/pitch residual."""
    rev = states.copy()
    angles = np.zeros(len(states), dtype=np.float64)
    prev_q = None
    for i, s in enumerate(states):
        R = quat_to_mat(np.array([s["qw"], s["qx"], s["qy"], s["qz"]], dtype=np.float64))
        phi = math.atan2(float(R[0, 2]), float(R[2, 2]))
        # Continuous unwrap to avoid sign jumps past pi; atan2 in [-pi,pi],
        # physical roll is monotonic 0 -> ~3.2 rad.
        if i and abs(phi - angles[i - 1]) > math.pi:
            phi = phi + (2 * math.pi if phi < angles[i - 1] else -2 * math.pi)
        angles[i] = phi
        R_res = rot_y(-phi) @ R
        R_rev = rot_y(-phi) @ R_res
        q = mat_to_quat(R_rev)
        if prev_q is not None and float(np.dot(prev_q, q)) < 0:
            q = -q
        prev_q = q
        rev["qw"][i], rev["qx"][i], rev["qy"][i], rev["qz"][i] = q
    return rev, angles


def token_stats(seg: np.ndarray):
    """Aggregate a 624x1344 ID/surface/range render into token grid 24x42.

    seg channels are BGR+A from cv2: id, surface_code, range_u8, visibility.
    Returns dict of token maps and per-cell representative car pixels.
    """
    local_id = seg[..., 0]
    local_surface = seg[..., 1]
    local_range = seg[..., 2].astype(np.float32) * (RANGE_MAX_M / 255.0)
    local_vis = seg[..., 3] == 255
    car = (local_id == 1) & local_vis
    vault = (local_id == 2) & local_vis

    owner = np.zeros((TOK_H, TOK_W), np.uint8)
    surf = np.full((TOK_H, TOK_W), 255, np.uint8)
    rng = np.zeros((TOK_H, TOK_W), np.float32)
    coverage = np.zeros((TOK_H, TOK_W), np.float32)
    rep_uv = np.full((TOK_H, TOK_W, 2), -1.0, np.float32)
    rep_range = np.zeros((TOK_H, TOK_W), np.float32)
    for h in range(TOK_H):
        y0p, y1p = h * 32, (h + 1) * 32
        y0 = max(0, y0p - PAD_TOP)
        y1 = min(RAW_H, y1p - PAD_TOP)
        if y1 <= y0:
            continue
        for w in range(TOK_W):
            x0, x1 = w * 32, min(RAW_W, (w + 1) * 32)
            sl = (slice(y0, y1), slice(x0, x1))
            valid = local_vis[sl]
            nvalid = int(valid.sum())
            if nvalid == 0:
                coverage[h, w] = 0.0
                continue
            ncar = int(car[sl].sum())
            nvault = int(vault[sl].sum())
            coverage[h, w] = ncar / float(nvalid)
            if ncar >= max(8, int(0.10 * nvalid)) and ncar >= nvault:
                owner[h, w] = 1
                cc = local_surface[sl][car[sl]]
                vals, counts = np.unique(cc, return_counts=True)
                code = int(vals[np.argmax(counts)])
                surf[h, w] = SURFACE_CLASS.get(code, 2)
                ys, xs = np.nonzero(car[sl])
                ys = ys + y0
                xs = xs + x0
                # representative pixel nearest to cell centroid of car pixels
                mu, mv = float(xs.mean()), float(ys.mean())
                k = int(np.argmin((xs - mu) ** 2 + (ys - mv) ** 2))
                rep_uv[h, w] = (float(xs[k]), float(ys[k]))
                rep_range[h, w] = float(local_range[ys[k], xs[k]])
                rng[h, w] = float(np.median(local_range[ys, xs]))
            elif nvault >= max(8, int(0.10 * nvalid)):
                owner[h, w] = 2
                ys, xs = np.nonzero(vault[sl])
                rng[h, w] = float(np.median(local_range[ys + y0, xs + x0]))
    return {
        "owner": owner,
        "surface": surf,
        "range_m": rng,
        "coverage": coverage,
        "rep_uv": rep_uv,
        "rep_range": rep_range,
        "car_pixels": int(car.sum()),
        "vault_pixels": int(vault.sum()),
    }


def project_point(world: np.ndarray, K: np.ndarray, R: np.ndarray, t: np.ndarray):
    cam = R @ world + t
    z = float(cam[2])
    if z <= 1e-6:
        return None, z
    pix = K @ cam
    return np.array([pix[0] / z, pix[1] / z], dtype=np.float64), z


def make_plan(tok_stats: dict, ticks: list[int]):
    """Create source/destination token indices for latent cells 1..31."""
    import lens  # noqa: PLC0415  (path inserted by caller)
    import body as B  # noqa: PLC0415
    import props  # noqa: PLC0415

    # Frame 0 source maps/poses
    s0 = TOKEN_MAPS[0]
    owner0 = s0["owner"]
    src_cells = [(h, w) for h in range(TOK_H) for w in range(TOK_W) if owner0[h, w] == 1]
    if not src_cells:
        raise RuntimeError("empty source car mask at frame 0")
    src_cells_arr = np.array(src_cells, dtype=np.int32)
    car0_set = set(src_cells)
    bg_cells = [(h, w) for h in range(TOK_H) for w in range(TOK_W) if owner0[h, w] != 1]
    bg_arr = np.array(bg_cells, dtype=np.int32)
    # nearest source car cell for projected points that fall outside the frame-0 mask
    nearest_car = np.zeros((TOK_H, TOK_W, 2), np.int16)
    nearest_bg = np.zeros((TOK_H, TOK_W, 2), np.int16)
    yy, xx = np.mgrid[0:TOK_H, 0:TOK_W]
    for h in range(TOK_H):
        for w in range(TOK_W):
            d2 = (src_cells_arr[:, 0] - h) ** 2 + (src_cells_arr[:, 1] - w) ** 2
            k = int(np.argmin(d2))
            nearest_car[h, w] = src_cells_arr[k]
            d2b = (bg_arr[:, 0] - h) ** 2 + (bg_arr[:, 1] - w) ** 2
            kb = int(np.argmin(d2b))
            nearest_bg[h, w] = bg_arr[kb]

    # Body wheel-center projection (explicit trajectories, same model as G47)
    body = B.load_body()
    names = [str(x).strip() for x in body.part_names]
    wheels = ("wheel_FL_mesh", "wheel_FR_mesh", "wheel_RL_mesh", "wheel_RR_mesh")
    wheel_ids = [names.index(x) for x in wheels]

    plan_dst, plan_src, plan_kind, plan_t, plan_dist = [], [], [], [], []
    cell_src_map = []
    frame_meta = []
    T = LATENT_T
    for t in range(T):
        f_req = min(FRAMES - 1, int(round(t * 107 / 32)))
        st = TOKEN_MAPS[f_req]
        if t == 0:
            cell_src_map.append(None)
            frame_meta.append({"latent_t": t, "support_frame": f_req, "mapped": False})
            continue
        tick = f_req * TICKS_PER_FRAME
        K, Rcam, tcam, eye = lens.sample(tick)
        tick = f_req * TICKS_PER_FRAME
        state = CAR_STATES[tick]
        Rbody, pos = props.pose(state)
        Rbody = np.asarray(Rbody, dtype=np.float64)
        pos = np.asarray(pos, dtype=np.float64)
        K0, Rcam0, tcam0, _ = lens.sample(0)
        state0 = CAR_STATES[0]
        Rbody0, pos0 = props.pose(state0)
        Rbody0 = np.asarray(Rbody0, dtype=np.float64)
        pos0 = np.asarray(pos0, dtype=np.float64)

        target_cells = [(h, w) for h in range(TOK_H) for w in range(TOK_W) if st["owner"][h, w] == 1]
        target_set = set(target_cells)

        # Forward-map every visible frame-0 car cell through the explicit 3D
        # rigid pose to this frame.  This keeps signed roll direction:
        # sign-reversing the roll moves source cells to opposite sides of the
        # target silhouette (an inverse nearest-cell fallback alone collapses
        # both signs to nearly the same map).
        src_uv = s0["rep_uv"]
        src_rng = s0["rep_range"]
        K0, Rcam0, tcam0, _ = lens.sample(0)
        state0 = CAR_STATES[0]
        Rbody0, pos0 = props.pose(state0)
        Rbody0 = np.asarray(Rbody0, dtype=np.float64)
        pos0 = np.asarray(pos0, dtype=np.float64)
        fwd_pix = np.full((len(src_cells), 2), np.nan, np.float64)
        for si, (hs, ws) in enumerate(src_cells):
            u0, v0 = src_uv[hs, ws]
            r0 = float(src_rng[hs, ws])
            if u0 < 0 or r0 <= 1e-4:
                continue
            d0 = np.linalg.inv(K0) @ np.array([u0, v0, 1.0], dtype=np.float64)
            cam0 = d0 / np.linalg.norm(d0) * r0
            world0 = Rcam0.T @ (cam0 - tcam0)
            local = Rbody0.T @ (world0 - pos0)
            worldf = Rbody @ local + pos
            pixf, zf = project_point(worldf, K, Rcam, tcam)
            if pixf is not None:
                fwd_pix[si] = pixf
        fwd_ok = np.isfinite(fwd_pix).all(axis=1)
        if not fwd_ok.any():
            raise RuntimeError("no forward-projected source car cells")
        fwd_src_ids = np.flatnonzero(fwd_ok)

        # For each target car cell choose the forward-projected frame-0 source
        # cell nearest its centre (padded 32 px token grid -> content pixels).
        target_car_cells = [(h, w) for h in range(TOK_H) for w in range(TOK_W) if st["owner"][h, w] == 1]
        fwd_tok = np.stack(
            [
                (fwd_pix[fwd_src_ids, 1] + PAD_TOP) / 32.0 - 0.5,
                (fwd_pix[fwd_src_ids, 0]) / 32.0 - 0.5,
            ],
            axis=1,
        )  # (row, col) continuous token coordinates
        target_cell_src = {}
        target_cell_dist = {}
        map_dists = []
        for ht, wt in target_car_cells:
            d2 = (fwd_tok[:, 0] - ht) ** 2 + (fwd_tok[:, 1] - wt) ** 2
            k = int(np.argmin(d2))
            si = int(fwd_src_ids[k])
            target_cell_src[(ht, wt)] = src_cells[si]
            dd = math.sqrt(float(d2[k]))
            target_cell_dist[(ht, wt)] = dd
            map_dists.append(dd)

        # Source-mask cells not covered by the target car mask become a
        # background-filled source hole (QWERTY object-control hole rule).
        req_cells = target_cells + [c for c in src_cells if c not in target_set]
        mapped = {}
        for h, w in req_cells:
            if (h, w) in target_set:
                src_cell = target_cell_src.get((h, w), tuple(int(x) for x in nearest_car[h, w]))
                kind = 0
            else:
                src_cell = tuple(int(x) for x in nearest_bg[h, w])
                kind = 3
            mapped[(h, w)] = (src_cell, kind)
            dlocal = int(t * TOK_H * TOK_W + h * TOK_W + w)
            slocal = int(src_cell[0] * TOK_W + src_cell[1])
            plan_dst.append(dlocal)
            plan_src.append(slocal)
            plan_kind.append(kind)
            plan_t.append(t)
            # v1.1 reliability: forward-reprojection distance for kind-0 target
            # cells (tokens); kind-3 hole fills are background, distance 0.
            plan_dist.append(float(target_cell_dist.get((h, w), 0.0)) if kind == 0 else 0.0)
        cell_src_map.append(mapped)
        frame_meta.append(
            {
                "latent_t": t,
                "support_frame": f_req,
                "mapped": True,
                "target_car_cells": len(target_cells),
                "hole_cells": len([c for c in src_cells if c not in target_set]),
                "used_cells": len(req_cells),
                "mean_forward_map_distance_tokens": round(float(np.mean(map_dists)), 3) if map_dists else None,
            }
        )

    # Wheel centers / roll center trajectories over support frames
    wheel_xy = np.full((FRAMES, 4, 2), np.nan, np.float32)
    wheel_z = np.full((FRAMES, 4), np.nan, np.float32)
    roll_centre = np.full((FRAMES, 2), np.nan, np.float32)
    for f in range(FRAMES):
        tick = f * TICKS_PER_FRAME
        K, Rcam, tcam, eye = lens.sample(tick)
        state = CAR_STATES[f * TICKS_PER_FRAME]
        Rbody, pos = props.pose(state)
        Rbody = np.asarray(Rbody, dtype=np.float64)
        pos = np.asarray(pos, dtype=np.float64)
        c, _ = project_point(pos, K, Rcam, tcam)
        if c is not None:
            roll_centre[f] = c
        m = B.deform_tick(body, CAR_STATES, tick, damage=True, coupled=True)
        p_local = m["position_local"]
        p_part = m["part"]
        for j, wid in enumerate(wheel_ids):
            vv = p_local[p_part == wid]
            if vv.size == 0:
                continue
            wc = vv.mean(axis=0) @ Rbody.T + pos
            xy, zc = project_point(wc, K, Rcam, tcam)
            if xy is not None:
                wheel_xy[f, j] = xy
                wheel_z[f, j] = float(np.linalg.norm(wc - eye))

    plan = {
        "dst_local": np.array(plan_dst, dtype=np.int32),
        "src_local": np.array(plan_src, dtype=np.int32),
        "kind": np.array(plan_kind, dtype=np.uint8),
        "latent_t": np.array(plan_t, dtype=np.uint8),
        "map_dist_tok": np.array(plan_dist, dtype=np.float32),
        "src_car_cells": src_cells_arr,
        "wheel_xy": wheel_xy,
        "wheel_range_m": wheel_z,
        "roll_centre_xy": roll_centre,
        "frame_meta": frame_meta,
    }
    return plan


# Globals set before make_plan calls.
TOKEN_MAPS = None
CAR_STATES = None


def main() -> None:
    global TOKEN_MAPS, CAR_STATES
    ART.mkdir(parents=True, exist_ok=True)
    EVID.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(PROGRAMS))
    import render  # noqa: PLC0415
    import lens  # noqa: PLC0415

    states = np.genfromtxt(STATES_PATH, delimiter=",", names=True).view(np.recarray)
    rev_states, roll_angles = make_reversed_states(states)
    np.savetxt(ART / "states-reversed.csv", np.column_stack([rev_states[n] for n in rev_states.dtype.names]),
               delimiter=",", header=",".join(rev_states.dtype.names), comments="", fmt="%.9g")

    t0 = time.time()
    g = render.Scene("support")
    g.support = None
    print("renderer ready", round(time.time() - t0, 2), flush=True)

    def render_seg(tick: int) -> np.ndarray:
        objects = g.assemble(tick)
        k, r, tr, eye = lens.sample(tick)
        s = g.shader
        s["seconds"].value = tick / 120.0
        s["camera"].write(np.ascontiguousarray(r.T, dtype="f"))
        s["eye"].value = tuple(eye)
        s["K"].value = (
            2 * k[0, 0] / render.W,
            2 * k[1, 1] / render.H,
            2 * k[0, 2] / render.W - 1,
            2 * k[1, 2] / render.H - 1,
        )
        s["neural"].write(np.tile(np.float32([1.0, 1.0, 1.0, 0.0]), (12, 1)).astype("f").tobytes())
        _im, seg = g.draw(objects, 0)
        return seg

    outputs = {}
    for arm, st in (("correct", states), ("reversed", rev_states)):
        render.a = st
        token_list = []
        ious = {}
        t1 = time.time()
        # Render sequentially so deform/camera caches stay warm.
        for f in range(FRAMES):
            tick = f * TICKS_PER_FRAME
            seg = render_seg(tick)
            ts = token_stats(seg)
            token_list.append(ts)
            if arm == "correct" and f in (0, 14, 24, 34, 40, 49, 56, 72, 84, 95) and (SUPPORT / f"support-{f:03d}.png").is_file():
                ref = cv2.imread(str(SUPPORT / f"support-{f:03d}.png"), cv2.IMREAD_UNCHANGED)
                car = (seg[..., 0] == 1) & (seg[..., 3] == 255)
                rcar = (ref[..., 0] == 1) & (ref[..., 3] == 255)
                ious[str(f)] = round(float((car & rcar).sum()) / max(1, int((car | rcar).sum())), 6)
            if f % 24 == 0:
                print(arm, "frame", f, round(time.time() - t1, 2), flush=True)
        outputs[arm] = token_list
        CAR_STATES = st
        TOKEN_MAPS = token_list
        plan = make_plan(token_list, [f * TICKS_PER_FRAME for f in range(FRAMES)])
        # Save geometry token maps (compact, reproducible evidence)
        owner = np.stack([x["owner"] for x in token_list], 0)
        surface = np.stack([x["surface"] for x in token_list], 0)
        range_m = np.stack([x["range_m"] for x in token_list], 0)
        coverage = np.stack([x["coverage"] for x in token_list], 0)
        np.savez_compressed(
            ART / f"geometry-{arm}.npz",
            owner=owner,
            surface=surface,
            range_m=range_m.astype(np.float16),
            coverage=coverage.astype(np.float16),
            wheel_xy=plan["wheel_xy"],
            wheel_range_m=plan["wheel_range_m"],
            roll_centre_xy=plan["roll_centre_xy"],
            roll_axis_local=np.array([0.0, 1.0, 0.0], np.float32),
            roll_angle_rad=(roll_angles[::TICKS_PER_FRAME] * (1.0 if arm == "correct" else -1.0)).astype(np.float32),
        )
        np.savez_compressed(
            ART / f"warp-{arm}.npz",
            dst_local=plan["dst_local"],
            src_local=plan["src_local"],
            kind=plan["kind"],
            latent_t=plan["latent_t"],
            src_car_cells=plan["src_car_cells"],
            latent_shape=np.array([LATENT_T, TOK_H, TOK_W], np.int32),
            map_dist_tok=plan["map_dist_tok"],
        )
        counts = {
            "total_warp_cells": int(len(plan["dst_local"])),
            "kind_counts": {
                str(k): int((plan["kind"] == k).sum()) for k in range(4)
            },
            "kind_meaning": {
                "0": "target car cell mapped to nearest forward-projected frame-0 car cell (explicit 3D pose/depth)",
                "1": "reserved (unused)",
                "2": "reserved (unused)",
                "3": "source-hole fill from nearest frame-0 background cell",
            },
            "map_dist_tok_note": "For kind 0: Euclidean distance in token units between target cell centre and nearest forward-reprojected frame-0 car cell. For kind 3: 0 (background query fill). Used by guidance v2.0 visibility confidence gate (warp only kind-0 cells with map_dist_tok <= max_map_dist_tokens; leave newly-exposed/far cells native).",
            "map_dist_tok_kind0_quantiles": {
                str(q): round(float(np.quantile(plan["map_dist_tok"][plan["kind"] == 0], q)), 4)
                for q in (0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0)
            } if int((plan["kind"] == 0).sum()) else None,
            "per_latent": plan["frame_meta"],
        }
        meta = {
            "schema": "g49-explicit-geometry-warp-v1.1",
            "arm": arm,
            "generated_by": "research/2026-12-24-g49/tools/geometry_maps.py",
            "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "token_grid": [LATENT_T, TOK_H, TOK_W],
            "source_frames": FRAMES,
            "latent_to_support_frame": "round(t*107/32), capped at 95",
            "surface_class_names": SURFACE_NAMES,
            "surface_encoding_note": "support render geom.y encodes 4 surface classes (wheel/door-trim/body-glass); it is not a full named mesh-part id. Explicit wheel-center and roll-center trajectories are included separately.",
            "correct_vs_reversed": "Only quaternion roll about local y is sign-reversed; camera, road, vault mesh/pose, translation, timing, body mesh and deformation columns are unchanged; no horizontal image mirror.",
            "roll_axis_local_y": [0.0, 1.0, 0.0],
            "roll_angle_deg_samples": {
                str(f): round(math.degrees(float(roll_angles[f * TICKS_PER_FRAME] * (1.0 if arm == "correct" else -1.0))), 2)
                for f in (0, 14, 24, 34, 40, 49, 56, 72, 84, 95)
            },
            "support_frame_ious_vs_existing_g47_renders": ious,
            "warp_counts": counts,
            "source_hashes": {
                "states_csv": sha256(STATES_PATH),
                "body_py": sha256(PROGRAMS / "body.py"),
                "props_py": sha256(PROGRAMS / "props.py"),
                "dolly_py": sha256(PROGRAMS / "dolly.py"),
                "lens_py": sha256(PROGRAMS / "lens.py"),
                "sedan_glb": sha256(ROOT / "research/2026-12-17-switchyard/vehicles/assets/sedan.glb"),
            },
            "output_sha_placeholder": None,
        }
        (ART / f"geometry-{arm}.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
        (ART / f"warp-{arm}.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
        print(arm, "saved; total cells", counts["total_warp_cells"], "kinds", counts["kind_counts"], "ious", ious, flush=True)
        if arm == "correct":
            # Save render images for evidence before overwriting arm
            pass

    # Visual evidence: token-grid owner/surface comparison for key frames + explicit wheels
    # Re-render selected frames for display (cheap), using correct/reversed states.
    frames_show = [14, 24, 28, 34, 40, 44, 49, 56, 72, 84]
    panels = []
    for arm, st in (("correct", states), ("reversed", rev_states)):
        render.a = st
        row = []
        colmap = np.array(
            [[35, 35, 35], [40, 190, 255], [60, 220, 80], [220, 120, 240]], dtype=np.uint8
        )
        for f in frames_show:
            seg = render_seg(f * TICKS_PER_FRAME)
            ts = token_stats(seg)
            vis = colmap[np.clip(ts["surface"], 0, 3)]
            vis[ts["owner"] != 1] = (30, 30, 30)
            vis = cv2.resize(vis[::-1], (336, 192), interpolation=cv2.INTER_NEAREST)
            cv2.putText(vis, f"{arm[:4]} F{f}", (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 255), 2, cv2.LINE_AA)
            row.append(vis)
        panels.append(np.hstack(row))
    cv2.imwrite(str(EVID / "geometry-roll-evidence.jpg"), np.vstack(panels), [cv2.IMWRITE_JPEG_QUALITY, 92])
    print("wrote", EVID / "geometry-roll-evidence.jpg", "elapsed", round(time.time() - t0, 1), flush=True)


if __name__ == "__main__":
    main()
