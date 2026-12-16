#!/usr/bin/env python3
"""Build source-level generation provenance for the directors-cut timeline.

The output is deliberately conservative: prompt text is copied only from an
original prompt file/request log.  Derived plates inherit the request of their
recorded source, but keep the derivation and its evidence separate.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


REPO = Path(__file__).resolve().parents[3]
EDIT = REPO / "research/2026-12-16-pickup/edit.json"
OUT = Path(__file__).with_name("sources.json")


# Conditions which were made by extracting a generated video's frame, rather
# than by an image-model request.  These must not inherit the upstream still's
# image prompt as though it had generated the extracted frame directly.
EXTRACTED_CONDITIONS: dict[str, dict[str, Any]] = {
    "61eeca7272f900551833a8754fdd1a4624d9ecc354b970b593089a2bb6da56ff": {
        "origin": "research/2026-12-15-redline/outputs/takes/58-switch.mp4",
        "frame": 138,
        "method": "从既有三车并行视频逐帧无损抽取；像素核对与第 138 帧完全一致。",
        "evidence": ["research/2026-12-15-crossing/README.md"],
    },
    "97ab64f42dc45324f46231f82ec6f30a3c2203603d8b2802042d4d9839492d78": {
        "origin": "research/2026-12-15-redline/outputs/takes/53-escape.mp4",
        "time_seconds": 5.958,
        "method": "从项目既有 53-escape 视频约 5.958 秒抽帧。",
        "evidence": ["research/2026-12-15-recast/README.md"],
    },
}


# Only mappings supported by a checked-in script or log are considered proved.
DERIVED: dict[str, dict[str, Any]] = {
    "research/2026-12-16-pickup/outputs/lift.mp4": {
        "origin": "research/2026-12-15-redline/outputs/takes/07-loader.mp4",
        "evidence": ["research/2026-12-16-pickup/logs/lift.json"],
        "method": "本地裁帧与逐帧裁切；未重新调用生成模型。",
        "confidence": "recorded",
    },
    "research/2026-12-15-recast/impact/outputs/hit.mp4": {
        "origin": "research/2026-12-15-redline/outputs/takes/46-hit.mp4",
        "evidence": [
            "research/2026-12-15-recast/impact/render.json",
            "research/2026-12-15-recast/impact/refine-impact.py",
            "research/2026-12-15-blackbox/impact/README.md",
        ],
        "method": "在黑箱刚体碎片版本上做局部碰撞增强与重编码；未重新调用生成模型。",
        "confidence": "recorded-chain",
    },
    "research/2026-12-15-recast/impact/outputs/roll.mp4": {
        "origin": "research/2026-12-15-redline/outputs/takes/47-roll.mp4",
        "evidence": [
            "research/2026-12-15-recast/impact/render.json",
            "research/2026-12-15-recast/impact/refine-impact.py",
            "research/2026-12-15-blackbox/bands.py",
            "research/2026-12-15-blackbox/impact/README.md",
        ],
        "method": "刚体碎片、车身条纹重投影及局部碰撞增强；未重新调用生成模型。",
        "confidence": "recorded-chain",
    },
    "research/2026-12-15-crossing/outputs/pass/17-corner-white-stripe.mp4": {
        "origin": "research/2026-12-15-redline/outputs/takes/17-corner.mp4",
        "evidence": ["research/2026-12-15-crossing/pass.py"],
        "method": "逐帧跟踪车体平面并合成白色车队条纹；保留原视频音轨。",
        "confidence": "recorded",
    },
    "research/2026-12-15-crossing/outputs/pass/42-wedge-paint.mp4": {
        "origin": "research/2026-12-15-redline/outputs/takes/42-wedge.mp4",
        "evidence": ["research/2026-12-15-crossing/paint.py", "research/2026-12-15-crossing/timeline.md"],
        "method": "原素材逐帧跟踪涂装合成；输入关系由输出命名和同轮记录共同支持。",
        "confidence": "name-and-record",
    },
    "research/2026-12-15-crossing/outputs/pass/86-lights-paint.mp4": {
        "origin": "research/2026-12-15-redline/outputs/takes/86-lights.mp4",
        "evidence": ["research/2026-12-15-crossing/paint.py", "research/2026-12-15-crossing/timeline.md"],
        "method": "原素材逐帧跟踪涂装合成；输入关系由输出命名和同轮记录共同支持。",
        "confidence": "name-and-record",
    },
    "research/2026-12-15-blackbox/outputs/optics/rain.mp4": {
        "origin": "research/2026-12-15-blackbox/outputs/takes/rail.mp4",
        "evidence": ["research/2026-12-15-blackbox/logs/rain-optics.json", "research/2026-12-15-blackbox/spray.py"],
        "method": "程序化三维高斯雨滴/水雾曝光合成。",
        "confidence": "recorded",
    },
    "research/2026-12-15-blackbox/outputs/optics/wake.mp4": {
        "origin": "research/2026-12-15-redline/outputs/takes/55-backlight.mp4",
        "evidence": ["research/2026-12-15-blackbox/logs/wake-optics.json", "research/2026-12-15-blackbox/spray.py"],
        "method": "程序化三维高斯尾流/水雾曝光合成。",
        "confidence": "recorded",
    },
    "research/2026-12-15-blackbox/outputs/optics/kitchen.mp4": {
        "origin": "research/2026-12-15-blackbox/outputs/takes/table.mp4",
        "evidence": ["research/2026-12-15-blackbox/logs/kitchen-optics.json", "research/2026-12-15-blackbox/kitchen.py"],
        "method": "在 H3 三脚架底片上合成两股数值平流的三维高斯蒸汽。",
        "confidence": "recorded",
    },
    # No checked-in render receipt was found for these three optics outputs.
    # The same-name H3 takes are retained as probable origins, never as facts.
    "research/2026-12-15-blackbox/outputs/optics/62-siren.mp4": {
        "origin": "research/2026-12-15-redline/outputs/takes/62-siren.mp4",
        "evidence": ["research/2026-12-15-blackbox/direct.py"],
        "method": "黑箱版光学后期；仓库未保留该输出的独立渲染回执。",
        "confidence": "filename-inference",
    },
    "research/2026-12-15-blackbox/outputs/optics/64-wait.mp4": {
        "origin": "research/2026-12-15-redline/outputs/takes/64-wait.mp4",
        "evidence": ["research/2026-12-15-blackbox/direct.py"],
        "method": "黑箱版光学后期；仓库未保留该输出的独立渲染回执。",
        "confidence": "filename-inference",
    },
}


def read_json(path: Path) -> Any:
    return json.loads(path.read_text())


def text(path: Path) -> str | None:
    if not path.is_file():
        return None
    value = path.read_text().strip()
    return value or None


def sha256(path: Path) -> str | None:
    if not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path) -> str:
    return path.resolve().relative_to(REPO).as_posix()


def experiment_root(source: str) -> Path:
    parts = Path(source).parts
    if len(parts) < 2 or parts[0] != "research":
        raise ValueError(f"source outside research: {source}")
    return REPO / parts[0] / parts[1]


def workflow_details(log: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    workflow = log.get("workflow")
    if not isinstance(workflow, dict):
        return result
    for node in workflow.values():
        if not isinstance(node, dict):
            continue
        node_type = str(node.get("class_type", ""))
        inputs = node.get("inputs", {})
        if not isinstance(inputs, dict):
            continue
        if "ImageToVideo" in node_type:
            result["prompt"] = inputs.get("prompt")
            result["width"] = inputs.get("width")
            result["height"] = inputs.get("height")
            result["frames"] = inputs.get("length")
        elif node_type == "BasicScheduler":
            result["steps"] = inputs.get("steps")
            result["denoise"] = inputs.get("denoise")
        elif node_type == "LoraLoaderModelOnly":
            result["lora"] = inputs.get("lora_name")
    return {key: value for key, value in result.items() if value is not None}


def links(paths: list[tuple[str, Path | str]]) -> list[dict[str, str]]:
    seen: set[str] = set()
    output: list[dict[str, str]] = []
    for label, value in paths:
        path = REPO / value if isinstance(value, str) else value
        if not path.is_file():
            continue
        location = rel(path)
        if location in seen:
            continue
        seen.add(location)
        output.append({"label": label, "path": location})
    return output


def centralized_recast(stem: str) -> dict[str, Any] | None:
    path = REPO / "research/2026-12-15-recast/logs/camera.json"
    if not path.is_file():
        return None
    for item in read_json(path).get("videos", []):
        if item.get("name") == stem:
            return item
    return None


def add_image_catalog_entry(
    catalog: dict[str, list[dict[str, Any]]],
    *,
    digest: str | None,
    path: Path | None,
    prompt_path: Path | None,
    log_path: Path,
    model: str | None,
    seed: Any,
    prompt_hash: str | None,
) -> None:
    if not digest:
        return
    prompt = text(prompt_path) if prompt_path else None
    catalog[digest].append(
        {
            "path": rel(path) if path and path.is_file() else None,
            "prompt": prompt,
            "prompt_path": rel(prompt_path) if prompt_path and prompt_path.is_file() else None,
            "model": model,
            "seed": seed,
            "prompt_sha256": prompt_hash,
            "log": rel(log_path),
        }
    )


def build_image_catalog() -> dict[str, list[dict[str, Any]]]:
    """Index actual still-generation receipts by their output hash."""
    catalog: dict[str, list[dict[str, Any]]] = defaultdict(list)
    roots = [
        REPO / "research/2026-12-15-redline",
        REPO / "research/2026-12-15-crossing",
        REPO / "research/2026-12-15-cockpit",
        REPO / "research/2026-12-15-blackbox",
        REPO / "research/2026-12-15-recast",
    ]
    for root in roots:
        for log_path in (root / "logs").glob("*-image.json"):
            data = read_json(log_path)
            name = log_path.stem.removesuffix("-image")
            add_image_catalog_entry(
                catalog,
                digest=data.get("sha256"),
                path=root / "outputs/frames" / f"{name}.png",
                prompt_path=root / "prompts" / f"{name}-image.txt",
                log_path=log_path,
                model=data.get("model"),
                seed=data.get("image_seed", data.get("seed")),
                prompt_hash=data.get("prompt_sha256"),
            )

    crossing = roots[1]
    stills_path = crossing / "logs/stills.out"
    if stills_path.is_file():
        for line in stills_path.read_text().splitlines():
            columns = line.split()
            if len(columns) != 4 or columns[-1] == "start":
                continue
            name, seed, _finished, digest = columns
            prompt_path = crossing / "prompts" / f"{name}-image.txt"
            prompt = text(prompt_path)
            add_image_catalog_entry(
                catalog,
                digest=digest,
                path=crossing / "outputs/frames" / f"{name}.png",
                prompt_path=prompt_path,
                log_path=stills_path,
                model="MiniMaxAI/MiniMax-H3-Image",
                seed=int(seed),
                # The receipt records the output hash but not the prompt hash;
                # this hash is computed from the exact submitted prompt file.
                prompt_hash=hashlib.sha256(prompt.encode()).hexdigest() if prompt else None,
            )

    redline = roots[0]
    generation_path = redline / "logs/generation.json"
    if generation_path.is_file():
        for name, data in read_json(generation_path).get("stills", {}).items():
            add_image_catalog_entry(
                catalog,
                digest=data.get("sha256"),
                path=redline / "outputs/frames" / f"{name}.png",
                prompt_path=redline / "prompts" / f"{name}-image.txt",
                log_path=generation_path,
                model="MiniMaxAI/MiniMax-H3-Image",
                seed=data.get("seed"),
                prompt_hash=data.get("prompt_sha256"),
            )

    recast = roots[-1]
    camera_path = recast / "logs/camera.json"
    if camera_path.is_file():
        for data in read_json(camera_path).get("images", []):
            name = data["name"]
            add_image_catalog_entry(
                catalog,
                digest=data.get("sha256"),
                path=recast / "outputs/frames" / f"{name}.png",
                prompt_path=recast / "prompts" / f"{name}-image.txt",
                log_path=camera_path,
                model=data.get("model"),
                seed=data.get("seed"),
                prompt_hash=data.get("prompt_sha256"),
            )

    cockpit = roots[2]
    plan_path = cockpit / "logs/blue-plan.json"
    events_path = cockpit / "logs/blue-events.json"
    if plan_path.is_file() and events_path.is_file():
        plan = read_json(plan_path)["image_request"]
        events = read_json(events_path)
        digest = next((item.get("sha256") for item in events if item.get("stage") == "image"), None)
        # The prompt exists inside the plan rather than in a standalone file.
        catalog[digest].append(
            {
                "path": rel(cockpit / "outputs/frames/blue.png"),
                "prompt": plan.get("prompt"),
                "prompt_path": None,
                "model": plan.get("model"),
                "seed": plan.get("seed"),
                "prompt_sha256": None,
                "log": rel(plan_path),
            }
        )
    return catalog


IMAGE_CATALOG = build_image_catalog()


def normalize_conditions(
    log: dict[str, Any],
    input_log: dict[str, Any],
    central: dict[str, Any] | None,
    root: Path,
    frame_path: Path,
) -> list[dict[str, Any]]:
    """Keep request conditions in their real paths and declared order."""
    raw: list[dict[str, Any]] = []
    for item in log.get("conditions", []):
        if isinstance(item, dict):
            raw.append(dict(item))
    if not raw:
        inputs = [dict(item) for item in input_log.get("input", []) if isinstance(item, dict)]
        for index, item in enumerate(inputs):
            # All checked-in input snapshots currently contain one fl2va input.
            # Retain an explicit source marker rather than pretending the role
            # was present in the snapshot itself.
            if "role" not in item and len(inputs) == 1:
                item["role"] = "first-frame"
                item["role_source"] = "single-fl2va-input"
            elif "role" not in item:
                item["role"] = f"input-{index}"
                item["role_source"] = "request-order-only"
            raw.append(item)
    if not raw and central and central.get("first_frame"):
        path = root / "outputs/frames" / central["first_frame"]
        raw.append(
            {
                "role": "first-frame",
                "path": rel(path),
                "sha256": central.get("image_sha256"),
                "role_source": "camera.json:first_frame",
            }
        )
    if not raw and log.get("image_sha256") and frame_path.is_file():
        raw.append(
            {
                "role": "first-frame",
                "path": rel(frame_path),
                "sha256": log.get("image_sha256"),
                "role_source": "video-receipt:image_sha256+fl2va",
            }
        )

    result: list[dict[str, Any]] = []
    seen: set[tuple[Any, Any, Any]] = set()
    for item in raw:
        key = (item.get("role"), item.get("path"), item.get("sha256"))
        if key in seen:
            continue
        seen.add(key)
        condition = {k: v for k, v in item.items() if k in {"role", "path", "sha256", "role_source"}}
        digest = condition.get("sha256")
        candidates = IMAGE_CATALOG.get(digest, [])
        if candidates:
            # Prefer an exact path receipt; otherwise a hash-identical still is
            # valid cross-name evidence and its original path stays visible.
            actual = condition.get("path")
            chosen = next((entry for entry in candidates if entry.get("path") == actual), candidates[0])
            condition["generation"] = chosen
            condition["condition_kind"] = "image-model-output"
        elif digest in EXTRACTED_CONDITIONS:
            condition["condition_kind"] = "extracted-video-frame"
            condition["derived_from"] = EXTRACTED_CONDITIONS[digest]
        else:
            condition["condition_kind"] = "unresolved-existing-image"
        result.append(condition)
    return result


def direct_record(source: str) -> dict[str, Any]:
    src = REPO / source
    root = experiment_root(source)
    stem = src.stem
    prompt_path = root / "prompts" / f"{stem}.txt"
    image_prompt_path = root / "prompts" / f"{stem}-image.txt"
    log_path = root / "logs" / f"{stem}.json"
    input_path = root / "logs" / f"{stem}-input.json"
    frame_path = root / "outputs" / "frames" / f"{stem}.png"
    log: dict[str, Any] = read_json(log_path) if log_path.is_file() else {}
    input_log: dict[str, Any] = read_json(input_path) if input_path.is_file() else {}
    central = centralized_recast(stem) if "2026-12-15-recast" in source else None

    prompt = input_log.get("prompt") or text(prompt_path)
    workflow = workflow_details(log)
    prompt = prompt or workflow.get("prompt")
    image_prompt = text(image_prompt_path)
    reference: str | None = None
    conditions = normalize_conditions(log, input_log, central, root, frame_path)
    for item in conditions:
        candidate = item.get("path")
        if isinstance(candidate, str) and (REPO / candidate).is_file():
            reference = candidate
            break
    if reference is None and frame_path.is_file():
        reference = rel(frame_path)

    model = log.get("model")
    mode = log.get("mode") or log.get("variant")
    seed = log.get("seed")
    output_hash = log.get("sha256")
    parameters: dict[str, Any] = {}
    for key in ("backend", "steps", "requested_seconds", "run_ms"):
        if key in log:
            parameters[key] = log[key]
    parameters.update({k: v for k, v in workflow.items() if k != "prompt"})

    if central:
        model = central.get("model", model)
        mode = central.get("mode", mode)
        seed = central.get("seed", seed)
        output_hash = central.get("sha256", output_hash)
        for key in ("steps", "stream", "first_frame", "image_sha256", "prompt_sha256"):
            if key in central:
                parameters[key] = central[key]
        # normalize_conditions already uses the real camera.json first_frame.

    # The prompt-to-video experiment records the expanded request in its plan.
    special_links: list[tuple[str, Path | str]] = []
    if source == "research/2026-12-15-cockpit/outputs/takes/blue.mp4":
        plan_path = root / "logs/blue-plan.json"
        plan = read_json(plan_path)
        video_request = plan["video_request"]
        image_request = plan["image_request"]
        prompt = video_request["prompt"]
        image_prompt = image_request["prompt"]
        model = video_request["model"]
        mode = video_request["task"]
        seed = video_request["seed"]
        parameters.update(video_request)
        special_links.append(("实际请求计划", plan_path))
        if not conditions:
            blue_frame = root / "outputs/frames/blue.png"
            conditions = [
                {
                    "role": "first-frame",
                    "path": rel(blue_frame),
                    "sha256": log.get("image_sha256"),
                    "role_source": "blue-plan-and-events",
                    "condition_kind": "image-model-output",
                    "generation": IMAGE_CATALOG.get(log.get("image_sha256"), [{}])[0],
                }
            ]
            reference = rel(blue_frame)

    # Resolve the top-level image fields from the actual first-frame condition,
    # not from the video's basename.  Every condition retains its own metadata.
    condition_generation: dict[str, Any] | None = None
    for role in ("first-frame", "reference", "last-frame"):
        condition_generation = next(
            (item.get("generation") for item in conditions if item.get("role") == role and item.get("generation")),
            None,
        )
        if condition_generation:
            break
    if condition_generation and condition_generation.get("prompt") is not None:
        image_prompt = condition_generation["prompt"]
        resolved_image_prompt_path = condition_generation.get("prompt_path")
        resolved_image_log = condition_generation.get("log")
    else:
        resolved_image_prompt_path = rel(image_prompt_path) if image_prompt_path.is_file() else None
        resolved_image_log = None
    condition_evidence_links: list[tuple[str, Path | str]] = []
    for condition in conditions:
        derived_from = condition.get("derived_from")
        if not isinstance(derived_from, dict):
            continue
        if derived_from.get("origin"):
            condition_evidence_links.append(("条件抽帧来源", derived_from["origin"]))
        condition_evidence_links.extend(
            ("条件来源证据", evidence) for evidence in derived_from.get("evidence", [])
        )

    if model is None and log.get("workflow"):
        model = "MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流）"
    if mode is None and log.get("workflow"):
        mode = "fl2va"
    if model is None and prompt is not None:
        model = "MiniMaxAI/MiniMax-H3（模型字段未在本条回执重复记录）"

    missing: list[str] = []
    if prompt is None:
        missing.append("原始视频提示词")
    if image_prompt is None:
        missing.append("首图提示词")
    if reference is None:
        missing.append("本地首图/参考图")
    if seed is None:
        missing.append("种子")
    note = "直接生成底片。"
    if missing:
        note += "仓库未找到" + "、".join(missing) + "；相应字段保持空值。"

    return {
        "prompt": prompt,
        "image_prompt": image_prompt,
        "model": model or "未知（无生成回执）",
        "seed": seed,
        "mode": mode or "unknown",
        "origin": source,
        "notes": note,
        "links": links(
            [
                ("视频提示词", prompt_path),
                ("首图提示词", image_prompt_path),
                ("实际条件对应的首图提示词", resolved_image_prompt_path) if resolved_image_prompt_path else ("", ""),
                ("首图生成回执", resolved_image_log) if resolved_image_log else ("", ""),
                ("生成回执", log_path),
                ("输入与提示词快照", input_path),
                *condition_evidence_links,
                *special_links,
            ]
        ),
        "reference": reference,
        "conditions": conditions,
        "image_model": condition_generation.get("model") if condition_generation else None,
        "image_seed": condition_generation.get("seed") if condition_generation else None,
        "image_prompt_sha256": condition_generation.get("prompt_sha256") if condition_generation else None,
        "image_prompt_source": resolved_image_prompt_path,
        "output_sha256": sha256(src),
        "receipt_output_sha256": output_hash,
        "prompt_sha256": log.get("prompt_sha256") or (central or {}).get("prompt_sha256"),
        "reference_sha256": log.get("image_sha256") or (central or {}).get("image_sha256"),
        "parameters": parameters,
        "provenance": "direct-generation" if prompt is not None else "incomplete-direct-record",
    }


def source_record(source: str) -> dict[str, Any]:
    if source == "research/2026-12-15-blackbox/outputs/optics/finding.mp4":
        return {
            "prompt": None,
            "image_prompt": None,
            "model": "本地后期输出（生成脚本/输入回执缺失）",
            "seed": None,
            "mode": "local-postprocess-unknown",
            "origin": source,
            "notes": "确认是黑箱剪辑使用的后期插入镜头，但仓库内未找到该 MP4 的生成脚本、输入底片或请求回执；不以剧情描述补写提示词。",
            "links": links([("剪辑引用", "research/2026-12-15-blackbox/direct.py")]),
            "reference": None,
            "conditions": [],
            "image_model": None,
            "image_seed": None,
            "image_prompt_sha256": None,
            "image_prompt_source": None,
            "output_sha256": sha256(REPO / source),
            "receipt_output_sha256": None,
            "prompt_sha256": None,
            "reference_sha256": None,
            "parameters": {},
            "provenance": "postprocess-missing-origin",
        }
    derived = DERIVED.get(source)
    if derived is None:
        return direct_record(source)
    origin = derived["origin"]
    base = direct_record(origin)
    origin_receipt_hash = base.get("receipt_output_sha256")
    evidence = [("后期溯源证据", item) for item in derived["evidence"]]
    base.update(
        {
            "origin": origin,
            "mode": f"{base['mode']} + local-postprocess",
            "notes": (
                derived["method"]
                + " 原始生成提示词、首图提示词、模型和种子继承自 origin，不代表后期输出发起过新的模型请求。"
                + (" 输入关系仅为文件名与同轮记录推断，未找到逐条渲染回执。" if derived["confidence"] == "filename-inference" else "")
            ),
            "links": base["links"] + links(evidence),
            "output_sha256": sha256(REPO / source),
            "origin_sha256": sha256(REPO / origin),
            "receipt_output_sha256": None,
            "origin_receipt_output_sha256": origin_receipt_hash,
            "provenance": f"derived-{derived['confidence']}",
            "postprocess": {"method": derived["method"], "evidence": derived["evidence"]},
        }
    )
    return base


def main() -> None:
    edit = read_json(EDIT)
    sources = sorted({item["source"] for item in edit})
    used = defaultdict(list)
    for index, item in enumerate(edit):
        used[item["source"]].append(index)
    records: dict[str, dict[str, Any]] = {}
    for source in sources:
        record = source_record(source)
        record["used_shot_indices"] = used[source]
        record["source_exists"] = (REPO / source).is_file()
        records[source] = record
    OUT.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n")

    counts = Counter(record["provenance"] for record in records.values())
    prompts = sum(record["prompt"] is not None for record in records.values())
    image_prompts = sum(record["image_prompt"] is not None for record in records.values())
    image_metadata = sum(record["image_model"] is not None for record in records.values())
    refs = sum(record["reference"] is not None for record in records.values())
    all_conditions = [condition for record in records.values() for condition in record["conditions"]]
    print(
        json.dumps(
            {
                "shots": len(edit),
                "sources": len(records),
                "prompt_covered": prompts,
                "image_prompt_covered": image_prompts,
                "image_metadata_covered": image_metadata,
                "reference_covered": refs,
                "sources_with_conditions": sum(bool(record["conditions"]) for record in records.values()),
                "conditions": len(all_conditions),
                "condition_roles": dict(sorted(Counter(item["role"] for item in all_conditions).items())),
                "condition_kinds": dict(
                    sorted(Counter(item["condition_kind"] for item in all_conditions).items())
                ),
                "provenance": dict(sorted(counts.items())),
                "output": rel(OUT),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
