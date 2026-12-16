#!/usr/bin/env python3
"""Audit V9.1 shot provenance and cross-shot vehicle state.

Only the Python standard library is used. NPZ files are inspected through
their NPY headers; array payloads are not imported into memory.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import struct
import sys
import zipfile
from pathlib import Path


HERE = Path(__file__).resolve().parent
RUN = HERE.parent
ROOT = RUN.parents[1]
EDIT = RUN / "finish/edit.json"
APPROACH = RUN / "logs/approach.json"
IMPACT = RUN / "logs/impact.json"
SOLVER = RUN / "solver/outputs/rollover.npz"
VEHICLE = RUN / "vehicle/outputs/canonical-mesh.npz"
REVIEW = RUN / "director/release-review.md"
OUTPUT = RUN / "logs/states.json"
TARGET_SHOTS = (86, 87, 88, 89, 78, 95, 97, 101, 108)


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(ROOT))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text())


def npz_headers(path: Path) -> dict[str, dict[str, object]]:
    """Read array name, dtype and shape without importing NumPy."""
    result: dict[str, dict[str, object]] = {}
    with zipfile.ZipFile(path) as archive:
        for member in archive.namelist():
            if not member.endswith(".npy"):
                continue
            with archive.open(member) as stream:
                if stream.read(6) != b"\x93NUMPY":
                    raise ValueError(f"invalid NPY member: {member}")
                major, minor = stream.read(2)
                size_bytes = 2 if major == 1 else 4
                size = struct.unpack("<H" if size_bytes == 2 else "<I", stream.read(size_bytes))[0]
                header = ast.literal_eval(stream.read(size).decode("latin1").strip())
            result[Path(member).stem] = {
                "shape": list(header["shape"]),
                "dtype": header["descr"],
                "fortran_order": bool(header["fortran_order"]),
                "npy_version": f"{major}.{minor}",
            }
    return result


def check(checks: list[dict[str, object]], check_id: str, status: str, evidence: str) -> None:
    checks.append({"id": check_id, "status": status, "evidence": evidence})


OBSERVATIONS = {
    86: {
        "frames": [4536, 4601],
        "observed": "白条车在两车之间明显变大，车灯和路面倒影沿虚线逼近；最后七格仍在两车后方。",
        "not_observed": "下一镜前蓝车如何让位没有拍到。",
    },
    87: {
        "frames": [4602, 4759],
        "observed": "黄车向前挣脱可读。黄车左尾和水雾遮住黑车右前角。",
        "not_observed": "无法确认哪一格开始传力，黑黄挤压的首触未通过。",
    },
    88: {
        "frames": [4760, 4805],
        "observed": "4760 蓝车掠过，4781 已露出追兵白条。",
        "not_observed": "蓝车从追近位置到让出碰撞通道的完整过程没有连续展示。",
    },
    89: {
        "frames": [4806, 5031],
        "observed": "主镜内连续看到前轮上升、右侧着地、车顶着地和滑停。",
        "not_observed": "4805 到 4806 灯圈、牌照、路面水花和护栏一起变样；墙根仍像平面遮片，碎片来源、轮胎压缩和悬架行程未证实。",
    },
    78: {
        "frames": [4048, 4205],
        "observed": "4122–4150 灰车从红车右边贴过。",
        "not_observed": "本镜不足以单独证明后续所有镜头使用完全相同的红车网格。",
    },
    95: {
        "frames": [5291, 5362],
        "observed": "5291 可见红车同侧损伤。",
        "not_observed": "单一帧位观察不能证明镜壳角度在所有中间镜头保持一致。",
    },
    97: {
        "frames": [5439, 5592],
        "observed": "5440 可见与第95镜同侧的损伤；与第95镜来自 span-c 的连续后段。",
        "not_observed": "跨过座舱切镜后的绝对三维状态没有独立结构记录。",
    },
    101: {
        "frames": [5759, 5906],
        "observed": "红车与灰车分路。",
        "not_observed": "分路距离太远，后视镜角度不可判。",
    },
    108: {
        "frames": [6307, 6442],
        "observed": "红车停车时同侧仍有损伤，右镜向外伸；6310–6321、6349–6360 后轮辐条相对轮拱发生变化。",
        "not_observed": "擦带比桥面镜头更厚；轮毂细节也变化，不能据此确认轮速正确。",
    },
}


TRANSITIONS = [
    {"from": 86, "to": 87, "status": "fail", "observed": "剪辑帧连续，但蓝车让位没有拍到，追近状态不能直接推出下一镜黑黄并排。"},
    {"from": 87, "to": 88, "status": "partial", "observed": "黄车挣脱和蓝车掠过均可读，传力首格被尾部和水雾遮挡。"},
    {"from": 88, "to": 89, "status": "fail", "observed": "4805→4806 多个车辆和环境特征同时改变；结构主镜内部连续，但入镜接点断档。"},
    {"from": 78, "to": 95, "status": "partial", "observed": "右侧擦碰后，后续可见同侧损伤；中间大量镜头未由统一三维状态覆盖。"},
    {"from": 95, "to": 97, "status": "pass", "observed": "两镜取自同一 span-c 源片的 0–71 与 72–225 连续区间，中间仅插入座舱切镜。"},
    {"from": 97, "to": 101, "status": "unknown", "observed": "分路镜距离过远，无法从已审画面确认镜壳与损伤细节。"},
    {"from": 101, "to": 108, "status": "partial", "observed": "停车时保留同侧损伤，但第101镜镜角不可判且第108镜擦带厚度改变。"},
]


def build() -> dict[str, object]:
    edit = load_json(EDIT)
    approach = load_json(APPROACH)
    impact = load_json(IMPACT)
    review = REVIEW.read_text()
    solver_headers = npz_headers(SOLVER)
    vehicle_headers = npz_headers(VEHICLE)
    checks: list[dict[str, object]] = []

    input_paths = (EDIT, APPROACH, IMPACT, SOLVER, VEHICLE, REVIEW)
    inputs = {rel(path): {"sha256": sha256(path), "bytes": path.stat().st_size} for path in input_paths}

    shots = []
    for human_shot in TARGET_SHOTS:
        index = human_shot - 1
        item = edit[index]
        source = ROOT / item["source"]
        frame_count = int(item["frames"])
        shots.append(
            {
                "shot": human_shot,
                "edit_index_zero_based": index,
                "master_frames": [int(item["at"]), int(item["at"]) + frame_count - 1],
                "source": item["source"],
                "source_first": int(item.get("first", 0)),
                "source_count": int(item["count"]),
                "edit_frames": frame_count,
                "source_sha256": sha256(source),
                "take": item.get("take"),
                "flip": bool(item.get("flip", False)),
                "intent_only": item.get("beat"),
                "visual_observation": OBSERVATIONS[human_shot],
                "hash_status": (
                    "verified_by_approach_log"
                    if human_shot == 86
                    else "edited_derivative_unpinned_upstream_only"
                    if human_shot == 89
                    else "captured_actual_unpinned"
                ),
            }
        )

    by_shot = {item["shot"]: item for item in shots}
    check(checks, "target-shots-present", "pass" if len(shots) == len(TARGET_SHOTS) else "fail", f"resolved {len(shots)} of {len(TARGET_SHOTS)} requested one-based shot numbers")
    sequence = [by_shot[n]["master_frames"] for n in (86, 87, 88, 89)]
    contiguous = all(sequence[i][1] + 1 == sequence[i + 1][0] for i in range(3))
    check(checks, "edit-ranges-86-89", "pass" if contiguous else "fail", str(sequence))

    approach_range = [approach["frames"][0]["master"], approach["frames"][-1]["master"]]
    check(checks, "approach-master-range", "pass" if approach_range == by_shot[86]["master_frames"] else "fail", f"log={approach_range}, edit={by_shot[86]['master_frames']}")
    approach_source = ROOT / by_shot[86]["source"]
    check(checks, "approach-output-hash", "pass" if sha256(approach_source) == approach["output_sha256"] else "fail", f"log={approach['output_sha256']}, actual={sha256(approach_source)}")

    check(checks, "impact-frame-count", "pass" if len(impact["frames"]) == by_shot[89]["edit_frames"] else "fail", f"log={len(impact['frames'])}, edit={by_shot[89]['edit_frames']}")
    check(checks, "impact-solver-hash", "pass" if impact["solver"] == sha256(SOLVER) else "fail", f"log={impact['solver']}, actual={sha256(SOLVER)}")
    roll_hash = by_shot[89]["source_sha256"]
    check(checks, "impact-output-vs-edited-source", "fail" if impact["output"] != roll_hash else "pass", f"impact.json pins upstream impact-held={impact['output']}; edit uses roll-wide={roll_hash}; no supplied log pins that derivative")

    solver_expected = {"structure_nodes_rest": [36, 3], "structure_nodes_xyz": [144, 36, 3], "structure_body_matrix": [144, 4, 4], "wheel_matrix": [144, 4, 4, 4]}
    solver_ok = all(solver_headers.get(name, {}).get("shape") == shape for name, shape in solver_expected.items())
    check(checks, "solver-contract", "pass" if solver_ok else "fail", json.dumps({name: solver_headers.get(name) for name in solver_expected}, ensure_ascii=False, sort_keys=True))
    vehicle_expected = {"vertices": [81239, 3], "triangles": [125992, 3], "triangle_material": [125992]}
    vehicle_ok = all(vehicle_headers.get(name, {}).get("shape") == shape for name, shape in vehicle_expected.items())
    check(checks, "vehicle-contract", "pass" if vehicle_ok else "fail", json.dumps({name: vehicle_headers.get(name) for name in vehicle_expected}, ensure_ascii=False, sort_keys=True))

    required_review_markers = ("最后七格仍在两车后方", "无法确认哪格开始传力", "4805→4806", "分路太远，镜角不可判", "不能据此确认轮速正确")
    review_ok = all(marker in review for marker in required_review_markers)
    check(checks, "review-evidence-markers", "pass" if review_ok else "fail", "release-review contains all five quoted observation anchors")

    for transition in TRANSITIONS:
        check(checks, f"visual-transition-{transition['from']}-{transition['to']}", transition["status"], transition["observed"])
    check(checks, "rollover-internal-sequence", "pass", "release review observes wheel rise, side landing, roof landing and slide-stop inside frames 4806–5031")
    check(checks, "collision-force-onset-visible", "fail", "tail and spray occlude the first force-transfer frame")
    check(checks, "wall-volume-visible", "fail", "frames 4909–4935 still read as a flat occluding patch")
    check(checks, "fragment-origin-visible", "fail", "review cannot trace detached black fragments to their source parts")
    check(checks, "tyre-suspension-visible", "unknown", "tyre compression and suspension travel were not verified")

    counts: dict[str, int] = {}
    for item in checks:
        counts[item["status"]] = counts.get(item["status"], 0) + 1
    return {
        "schema": 1,
        "scope": "V9.1 one-based shots 86/87/88/89 and red-car shots 78/95/97/101/108",
        "numbering": "shot numbers in this audit are one-based; edit.json keys are zero-based",
        "evidence_policy": "intent_only is copied from edit metadata and is never treated as a visual observation",
        "inputs": inputs,
        "npz_contracts": {"solver": solver_headers, "vehicle": vehicle_headers},
        "shots": sorted(shots, key=lambda item: item["shot"]),
        "transitions": TRANSITIONS,
        "checks": checks,
        "summary": {"counts": counts, "release_ready": False, "blocking_failures": [item["id"] for item in checks if item["status"] == "fail"]},
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail if states.json is absent or stale")
    args = parser.parse_args()
    document = build()
    encoded = json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.check:
        if not OUTPUT.is_file() or OUTPUT.read_text() != encoded:
            print(f"stale audit: {rel(OUTPUT)}", file=sys.stderr)
            raise SystemExit(1)
        print(f"audit current: {rel(OUTPUT)}")
        return
    OUTPUT.write_text(encoded)
    print(json.dumps(document["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
