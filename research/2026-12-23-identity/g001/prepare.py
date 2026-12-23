#!/usr/bin/env python3
"""G47 g001 prepare: explicit instance atlas from rebar support renders.

Run from the repository root without arguments:
    .runtime/gl/bin/python research/2026-12-23-identity/g001/prepare.py

Output: research/2026-12-23-identity/g001/instance.npz
The atlas carries real visible ownership from the z-buffered support RGBA
renders, the quantized depth that the renderer actually emitted, and wheel
centres projected from explicit body geometry. Nothing hidden is invented:
a pixel that is not visible gets owner=0, depth_valid=0.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import cv2
import numpy as np

GOAL = Path(__file__).resolve()
OUT = GOAL.parent / "instance.npz"
ROOT = GOAL.parents[3]
SUPPORT = ROOT / ".runtime" / "rebar" / "support"
PROGRAMS = ROOT / "research" / "2026-12-23-rebar" / "programs"

RAW_H, RAW_W = 624, 1344
MAP_H, MAP_W = 256, 448
CONTENT_TOP = 24  # 768-padded RGB frame: 624 content rows sit at 72:696; /3 -> 24:232
SUPPORT_FRAMES = 96
OUT_FRAMES = 107
DEPTH_UNIT_M = 65.0 / 255.0  # renderer encodes B=depth/65 into uint8
WHEELS = ("wheel_FL_mesh", "wheel_FR_mesh", "wheel_RL_mesh", "wheel_RR_mesh")


def _sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fp:
        for chunk in iter(lambda: fp.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _block_counts(mask: np.ndarray) -> np.ndarray:
    """Sum a full-res boolean mask into 3x3 cells -> (208,448)."""
    return mask.reshape(RAW_H // 3, 3, RAW_W // 3, 3).sum(axis=(1, 3), dtype=np.uint8)


def _block_sum(values: np.ndarray) -> np.ndarray:
    """Sum uint32 per-pixel values into 3x3 cells -> (208,448)."""
    return values.reshape(RAW_H // 3, 3, RAW_W // 3, 3).sum(axis=(1, 3))


def _region_stats(mask: np.ndarray, depth_m: np.ndarray):
    ys, xs = np.nonzero(mask)
    if ys.size == 0:
        return (-1, -1, -1, -1), (np.nan, np.nan), (np.nan, np.nan, np.nan)
    bbox = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    centroid = (float(xs.mean()), float(ys.mean()))
    d = depth_m[ys, xs]
    p10, p50, p90 = np.percentile(d, [10.0, 50.0, 90.0])
    return bbox, centroid, (float(p10), float(p50), float(p90))


def _project_wheels():
    """Project explicit wheel centres with the support variant's dolly camera.

    Returns xy (96,4,2), centre depth (96,4), code of the owning part at the
    projected pixel (96,4). Only part==wheel and id==1 counts as visible.
    """
    sys.path.insert(0, str(PROGRAMS))
    import dolly  # noqa: PLC0415
    import body as B  # noqa: PLC0415
    import props  # noqa: PLC0415

    eye, rot, trans, kk = dolly.setup()
    body = B.load_body()
    names = [str(x).strip() for x in body.part_names]
    missing = [w for w in WHEELS if w not in names]
    if missing:
        raise RuntimeError(f"explicit body missing wheel parts: {missing}")
    xy = np.full((SUPPORT_FRAMES, 4, 2), np.nan, np.float32)
    cdepth = np.full((SUPPORT_FRAMES, 4), np.nan, np.float32)
    for i in range(SUPPORT_FRAMES):
        tick = 5 * i
        m = B.deform_tick(body, props.a, tick, damage=True, coupled=True)
        pose_rot, pose_xyz = props.pose(props.a[tick])
        pos = m["position_local"]
        part = m["part"]
        for j, wname in enumerate(WHEELS):
            w = pos[part == names.index(wname)] @ pose_rot.T + pose_xyz
            if w.size == 0:
                continue
            c = w.mean(axis=0)
            cam = c @ rot[tick].T + trans[tick]
            if cam[2] <= 1e-6:
                continue
            pix = kk[tick] @ cam
            xy[i, j] = pix[:2] / cam[2]
            cdepth[i, j] = cam[2]
    return xy, cdepth, eye


def main() -> None:
    files = [SUPPORT / f"support-{i:03d}.png" for i in range(SUPPORT_FRAMES)]
    absent = [str(p) for p in files if not p.is_file()]
    if absent:
        raise FileNotFoundError(f"missing support renders: {absent[:3]} (+{max(0, len(absent) - 3)} more)")

    # Padded 107-frame arrays. Frames 96..106 repeat frame 95, matching the
    # coordinator's 107-frame H3 input (96 real frames + 11 held frames).
    owner = np.zeros((OUT_FRAMES, MAP_H, MAP_W), np.uint8)
    car_cov = np.zeros((OUT_FRAMES, MAP_H, MAP_W), np.uint8)
    vault_cov = np.zeros((OUT_FRAMES, MAP_H, MAP_W), np.uint8)
    depth_z = np.zeros((OUT_FRAMES, MAP_H, MAP_W), np.uint8)
    depth_valid = np.zeros((OUT_FRAMES, MAP_H, MAP_W), np.uint8)
    in_frame = np.zeros((MAP_H, MAP_W), np.uint8)
    in_frame[CONTENT_TOP:CONTENT_TOP + RAW_H // 3, :] = 1

    frame_area = np.zeros((OUT_FRAMES, 2), np.int32)
    frame_bbox = np.full((OUT_FRAMES, 2, 4), -1, np.int32)
    frame_centroid = np.full((OUT_FRAMES, 2, 2), np.nan, np.float32)
    frame_depth = np.full((OUT_FRAMES, 2, 3), np.nan, np.float32)  # p10,p50,p90 metres
    frame_front = np.zeros((OUT_FRAMES,), np.int8)  # 0 unknown, 1 car nearer, 2 vault nearer
    wheel_xy, wheel_cdepth, eye = _project_wheels()
    wheel_xy = np.concatenate([wheel_xy, np.repeat(wheel_xy[-1:], OUT_FRAMES - SUPPORT_FRAMES, 0)], 0)
    wheel_cdepth = np.concatenate([wheel_cdepth, np.repeat(wheel_cdepth[-1:], OUT_FRAMES - SUPPORT_FRAMES, 0)], 0)
    wheel_visible = np.zeros((OUT_FRAMES, 4), bool)
    wheel_part_code = np.full((OUT_FRAMES, 4), -1, np.int16)
    wheel_depth_quant_m = np.full((OUT_FRAMES, 4), np.nan, np.float32)

    for i, p in enumerate(files):
        bgra = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
        if bgra is None or bgra.shape != (RAW_H, RAW_W, 4):
            raise RuntimeError(f"bad support render {p}: {None if bgra is None else bgra.shape}")
        # cv2 returns BGRA. rebar/controls.py splits the same file as
        # id, part, z, vis, verified against the renders and id values 0..6.
        idc, part, z, vis = cv2.split(bgra)
        foreground = vis == 255
        car = (idc == 1) & foreground
        vault = (idc == 2) & foreground
        if not np.array_equal(foreground, car | vault | ((idc >= 3) & foreground)):
            raise RuntimeError("unexpected alpha/id combination in support render")

        n_car = _block_counts(car)
        n_vault = _block_counts(vault)
        # Cell owner = class with more visible pixels in this 3x3 block.
        # owner is exclusive by construction; 0 = no hero instance visible.
        car_wins = (n_car > 0) & (n_car >= n_vault)
        vault_wins = (n_vault > 0) & ~car_wins
        om = np.zeros((RAW_H // 3, RAW_W // 3), np.uint8)
        om[car_wins] = 1
        om[vault_wins] = 2
        car_cov_i = np.rint(n_car.astype(np.float32) * (255.0 / 9.0)).astype(np.uint8)
        vault_cov_i = np.rint(n_vault.astype(np.float32) * (255.0 / 9.0)).astype(np.uint8)
        z_i = np.zeros((RAW_H // 3, RAW_W // 3), np.uint8)
        for k, wins, mask in ((1, car_wins, car), (2, vault_wins, vault)):
            zsum = _block_sum(np.where(mask, z.astype(np.uint32), np.uint32(0)))
            nsel = np.where(wins, np.where(k == 1, n_car, n_vault), 0).astype(np.uint32)
            mean_z = np.divide(zsum, nsel, out=np.zeros_like(zsum, dtype=np.float32), where=nsel > 0)
            z_i[wins] = np.clip(np.rint(mean_z[wins]), 0, 255).astype(np.uint8)
        top = CONTENT_TOP
        owner[i, top:top + RAW_H // 3] = om
        car_cov[i, top:top + RAW_H // 3] = car_cov_i
        vault_cov[i, top:top + RAW_H // 3] = vault_cov_i
        depth_z[i, top:top + RAW_H // 3] = z_i
        depth_valid[i, top:top + RAW_H // 3] = (om > 0).astype(np.uint8)

        depth_m = z.astype(np.float32) * DEPTH_UNIT_M
        stats = []
        for k, mask in ((0, car), (1, vault)):
            bbox, centroid, pstats = _region_stats(mask, depth_m)
            frame_bbox[i, k] = bbox
            frame_centroid[i, k] = centroid
            frame_depth[i, k] = pstats
            frame_area[i, k] = int(mask.sum())
            stats.append(pstats)
        if np.isfinite(stats[0][1]) and np.isfinite(stats[1][1]):
            # Compare only visible-pixel median quantized depth. Not a claim
            # about hidden parts or exact metres.
            if stats[0][1] < stats[1][1]:
                frame_front[i] = 1
            elif stats[1][1] < stats[0][1]:
                frame_front[i] = 2
        for j in range(4):
            x, y = wheel_xy[i, j]
            if not (np.isfinite(x) and np.isfinite(y)):
                continue
            ix, iy = int(round(float(x))), int(round(float(y)))
            if 0 <= ix < RAW_W and 0 <= iy < RAW_H:
                wheel_part_code[i, j] = int(part[iy, ix])
                if idc[iy, ix] == 1 and part[iy, ix] == 0 and vis[iy, ix] == 255:
                    wheel_visible[i, j] = True
                    wheel_depth_quant_m[i, j] = float(z[iy, ix]) * DEPTH_UNIT_M

    # Held frames: exact repetition of the last real frame, nothing modelled.
    for name, arr in (("owner", owner), ("car_cov", car_cov), ("vault_cov", vault_cov),
                      ("depth_z", depth_z), ("depth_valid", depth_valid)):
        arr[SUPPORT_FRAMES:] = arr[SUPPORT_FRAMES - 1]
    frame_area[SUPPORT_FRAMES:] = frame_area[SUPPORT_FRAMES - 1]
    frame_bbox[SUPPORT_FRAMES:] = frame_bbox[SUPPORT_FRAMES - 1]
    frame_centroid[SUPPORT_FRAMES:] = frame_centroid[SUPPORT_FRAMES - 1]
    frame_depth[SUPPORT_FRAMES:] = frame_depth[SUPPORT_FRAMES - 1]
    frame_front[SUPPORT_FRAMES:] = frame_front[SUPPORT_FRAMES - 1]
    wheel_visible[SUPPORT_FRAMES:] = wheel_visible[SUPPORT_FRAMES - 1]
    wheel_part_code[SUPPORT_FRAMES:] = wheel_part_code[SUPPORT_FRAMES - 1]
    wheel_depth_quant_m[SUPPORT_FRAMES:] = wheel_depth_quant_m[SUPPORT_FRAMES - 1]

    track_ids = np.array([1, 2], np.int16)
    track_names = np.array(["police_car", "vault"], dtype="<U16")
    track_vis = np.stack([frame_area[:, 0] > 0, frame_area[:, 1] > 0], axis=1)

    meta = {
        "schema": "g47-identity-instance-v1",
        "generated_by": "research/2026-12-23-identity/g001/prepare.py",
        "support_frames": SUPPORT_FRAMES,
        "padded_frames": OUT_FRAMES,
        "pad_policy": "frames 96..106 = exact copy of frame 95",
        "raw_hw": [RAW_H, RAW_W],
        "map_hw": [MAP_H, MAP_W],
        "content_rows": [CONTENT_TOP, CONTENT_TOP + RAW_H // 3],
        "cell": 3,
        "owner_values": {"0": "no hero instance visible (never used as depth)", "1": "police car (support id 1)", "2": "vault (support id 2)"},
        "owner_rule": "3x3 cell assigned to class with more visible pixels; ties impossible for nonzero disjoint counts except car>=vault",
        "depth_unit_m": DEPTH_UNIT_M,
        "depth_semantics": "visible z-buffered surface depth only: z_uint8 * 65/255; per-cell depth_z is the mean of chosen-class z bytes; depth_valid=owner>0; hidden depth unknown; 0 never means a real depth",
        "frame_depth_semantics": "p10/p50/p90 of visible-pixel quantized metres for each class per real frame; NaN if absent",
        "wheel_xy_semantics": "explicit deformed wheel-mesh centroid projected by support dolly camera; NOT a visible measurement; wheel_visible uses nearest support pixel id==1, part==0, vis==255; centre projection may be occluded by body",
        "wheel_names": list(WHEELS),
        "wheel_front_flags": [True, True, False, False],
        "wheel_visible_frame_counts": wheel_visible[:SUPPORT_FRAMES].sum(axis=0).astype(int).tolist(),
        "wheel_visible_frames_FL": np.flatnonzero(wheel_visible[:SUPPORT_FRAMES, 0]).astype(int).tolist(),
        "front_rule": "compare visible median depth (p50) of car and vault; 1 car nearer, 2 vault nearer, 0 unknown",
        "front_frame_counts": [int((frame_front[:SUPPORT_FRAMES] == k).sum()) for k in (1, 2, 0)],
        "support_sha256": {p.name: _sha_file(p) for p in files},
        "dolly_setup_eye_tick0": [round(float(x), 6) for x in np.asarray(eye)[0].tolist()],
        "sources": [
            ".runtime/rebar/support/support-000..095.png (visible-id RGBA)",
            "research/2026-12-23-rebar/programs/{body,props,dolly}.py (explicit wheel geometry + support camera)",
        ],
        "limits": [
            "owner/cov come from explicit support renders of the pre-existing damage geometry; they are guidance labels, not a measurement of what H3 decodes",
            "only visible surfaces exist; no hidden-instance depth, no true pixel-level intersection",
            "far cars/hydrant/etc are not tracked; only 2 hero instances",
            "sky/trees/buildings have no depth in these renders",
        ],
    }

    out_dir = OUT.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        OUT,
        owner=owner, car_cov=car_cov, vault_cov=vault_cov,
        depth_z=depth_z, depth_valid=depth_valid, in_frame=in_frame,
        frame_area_px=frame_area, frame_bbox_xyxy=frame_bbox,
        frame_centroid_xy=frame_centroid, frame_depth_p10_p50_p90_m=frame_depth,
        frame_front=frame_front,
        wheel_xy=wheel_xy, wheel_center_depth_m=wheel_cdepth,
        wheel_visible=wheel_visible, wheel_part_code=wheel_part_code,
        wheel_visible_depth_m=wheel_depth_quant_m,
        track_ids=track_ids, track_names=track_names, track_vis=track_vis,
        meta_json=np.array(json.dumps(meta, ensure_ascii=False)),
    )
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")
    print("frames", OUT_FRAMES, "car px", int(frame_area[:, 0].min()), int(frame_area[:, 0].max()),
          "vault px", int(frame_area[:, 1].min()), int(frame_area[:, 1].max()))
    print("front counts car/vault/unknown", meta["front_frame_counts"])
    print("wheel visible frame counts", meta["wheel_visible_frame_counts"])
    print("owner cells per frame (min/max)", int((owner[:96] == 1).sum((1, 2)).min()), int((owner[:96] == 1).sum((1, 2)).max()),
          "vault", int((owner[:96] == 2).sum((1, 2)).min()), int((owner[:96] == 2).sum((1, 2)).max()))


if __name__ == "__main__":
    main()
