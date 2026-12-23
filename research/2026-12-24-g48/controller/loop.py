#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""G48 可重入控制程序（纯标准库）。

职责边界：
  * plan          生成/校验 controller/rounds/<round>.json（mode/seed/policy/诊断文件）；
  * submit        只按用户配置的启动命令模板 G48_SUBMIT_CMD 实际发起生成，并把发起痕迹写进
                  logs/<name>.submitted.json（占位文件存在即拒绝重复提交）；
  * collect       回收每个 seed 的成片与评审，调用冻结的 tools/evaluate.py::evaluate(...) 判定，
                  把逐字段实测结果与哈希绑定写进 evidence/round-<round>.json；
  * review-check  用哈希重新核对证据绑定（视频、评审文件/评审记录、代码、round 规格、seed），
                  并重算 gate_status / round_pass，任何字符串 "true" 都不会被当成通过；
  * revise        读证据 + 当前 policy，按 policy 内的证据驱动规则生成新版本 policy
                  （switch_mechanism / targeted_hypothesis / confirm / needs_more_evidence / unresolved）；
  * replay        在临时沙箱里从 tests/fixtures 的固定证据 JSON（或证据 CSV）重放 revise，
                  与 golden 期望比对并输出 diff 摘要；
  * status        打印账本、最新 policy 与各 round 状态。

本程序不生成视频、不修改 tools/evaluate.py、不补写评审，也不把代理目检冒充人类评审。
控制器只在冻结评价器之上做更严格的晋级检查，不放松任何阈值。
所有哈希绑定都是完整性核对（不是签名）：能防止误改与朴素篡改，不能防止能同时改写全部
证据与期望的恶意方。纯标准库；只有调用真实 evaluate() 时才依赖 tools/evaluate.py 自身的 numpy。
"""
from __future__ import annotations

import argparse
import ast
import copy
import csv
import datetime
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parent.parent

SCHEMA_EVIDENCE = "g48-round-evidence/1"
SCHEMA_POLICY = "g48-policy/1"
SCHEMA_ROUND = "g48-round/1"
SCHEMA_LEDGER = "g48-policy-history/1"

ROUND_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
# 控制器接受的白名单。注意：stock h3/run48.sh 只认 STOCK_RUN48_MODES，prs-zero 是
# PRS 假设要求的“零条件对照”，需要 G48_SUBMIT_CMD 包装器或 h3 侧实现来承载。
ALLOWED_MODES = ("bare", "cpfa", "cpfa-shuffle", "cpfa-zero", "prs", "shuffle", "prs-zero", "prs-tr", "prs-tr-shuffle", "prs-tr-zero")
STOCK_RUN48_MODES = ("bare", "cpfa", "cpfa-shuffle", "cpfa-zero", "prs", "shuffle", "prs-tr", "prs-tr-shuffle", "prs-tr-zero")

# 与 tools/evaluate.py 的 FROZEN["review_fields"] 对齐；review-check 会用 AST 读取
# 当前 tools/evaluate.py 的 FROZEN 做一致性核对，确保这里没有偷偷漂移。
REVIEW_FIELDS = (
    "single_vehicle_single_vault",
    "single_handwheel",
    "roll_direction_matches_geometry",
    "roof_contact_timing",
)
REVIEW_VALUES = ("pass", "fail", "unknown")
REVIEWER_TYPES = ("human", "agent", "model")
FAILURE_KEY_ORDER = list(REVIEW_FIELDS) + ["late_orange_candidate"]
UNKNOWN_KEY_ORDER = list(REVIEW_FIELDS) + ["review_missing", "video_missing", "decode_incomplete"]
REVIEW_FRAMES = 96

DEFAULT_TAKE_TEMPLATE = "takes/{name}.mp4"
DEFAULT_REVIEW_TEMPLATE = "review/{round}-review.json"
# 兜底查找布局：先看声明的模板，再按本地已有布局找。
FALLBACK_TAKE_TEMPLATES = (
    "takes/{name}.mp4",
    "media/{name}-96.mp4",
    "media/{name}.mp4",
    "outputs/{name}.mp4",
)
FALLBACK_REVIEW_TEMPLATES = (
    "review/{round}-review.json",
    "review/{name}-review.json",
    "review/{name}.review.json",
)
DEFAULT_DIAGNOSTICS = {
    "pulse_mapping": "evidence/pulse-mapping.json",
    "adapter_meta": "h3/adapter.json",
    "encoder_meta": "h3/encoder.json",
}

# 固定门禁列表：每个生成的 policy 的 hypothesis.fixed_gates 必须原样引用这组内容。
FIXED_GATES = [
    "逐种子门禁：对每个预注册 seed 单独判定；任意一个 seed 的任一硬门失败即整轮 FAIL，不得用平均分/总分掩盖单个种子退步。",
    "只有全部 seed 都 PASS 才允许 round_pass=true；round_pass 只能由 collect 依据实测证据计算，不接受命令行参数或外部布尔值/字符串直接晋级。",
    "评审四字段(single_vehicle_single_vault, single_handwheel, roll_direction_matches_geometry, roof_contact_timing)只接受显式字符串 'pass'/'fail'/'unknown'；缺字段、'true'/'false'/'0'/'1' 等字符串布尔值或其它取值一律不算 pass。",
    "任一评审字段 fail 或出现晚段饱和橙光候选(late_orange_candidate)或解码不完整/视频缺失 → 该 seed FAIL；评审缺失、字段 unknown、置信度低/未知或评审者类型未知 → ABSTAIN/NEEDS_AGENT_REVIEW，不得 PASS。",
    "证据必须绑定视频 sha256、seed、评审文件 sha256 与单条评审记录 sha256、reviewer_type、round 规格 sha256、代码 sha256；review-check 重算任一不符即绑定失败。",
    "评审者类型如实记录(human/agent/model/unknown)；控制器不生成、不补写评审内容，不把代理目检冒充人类评审；没有可核对的评审就停在 NEEDS_AGENT_REVIEW。",
    "验收标准冻结为 tools/evaluate.py 的 FROZEN(g48-eval-1)；策略只能收紧、不得修改或绕过其阈值、字段与判定逻辑。",
    "ABSTAIN/未知证据不触发机制切换，只记录 needs_more_evidence；规则表无命中时记录 unresolved 并建议代理人工决定，不假装自动化成功。",
    "基于失败证据改写策略时，新假设必须引用本轮实际失败键(addresses_failure_keys)，附带同种子 zero/shuffle 消融对照与固定门禁列表；假设状态只能是待验证(pending_validation)，不得写成已成功。",
]

_MISSING = object()


class ControllerError(Exception):
    """控制器可预期的使用/校验错误（CLI 退出码 1）。"""


# --------------------------------------------------------------------------------------
# 基础工具
# --------------------------------------------------------------------------------------

def now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def canonical_sha(obj) -> str:
    return sha256_bytes(canonical_json(obj).encode("utf-8"))


def dump_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2) + "\n"


def write_json(path, obj) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp.{os.getpid()}")
    tmp.write_text(dump_json(obj), encoding="utf-8")
    os.replace(tmp, path)


def load_json(path):
    path = Path(path)
    if not path.is_file():
        raise ControllerError(f"文件不存在: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        raise ControllerError(f"JSON 解析失败: {path}: {e}") from e


def rel_to_root(root: Path, p) -> str:
    p = Path(p)
    try:
        return p.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(p.resolve())


def resolve_root(cli_root=None) -> Path:
    if cli_root:
        return Path(cli_root).resolve()
    env = os.environ.get("G48_ROOT")
    if env:
        return Path(env).resolve()
    return DEFAULT_ROOT


def resolve_input_path(root: Path, p) -> Path:
    """CLI 传入的相对路径：先按当前工作目录找，找不到再按 root 解析。"""
    pp = Path(p)
    if pp.is_absolute():
        return pp
    if pp.exists():
        return pp.resolve()
    return (root / pp)


def _is_num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _jsonable(v):
    if v is _MISSING:
        return "<missing>"
    return v


# --------------------------------------------------------------------------------------
# seed / mode / round 名 的硬校验
# --------------------------------------------------------------------------------------

def validate_round_name(name) -> str:
    if not isinstance(name, str) or not ROUND_NAME_RE.match(name):
        raise ControllerError(
            f"round 名非法: {name!r}（只允许小写字母、数字、连字符，以字母或数字开头，长度 1..64）")
    return name


def validate_seed(seed) -> int:
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ControllerError(f"seed 必须是 int（不接受 bool/float/str），收到 {type(seed).__name__}: {seed!r}")
    if seed < 0:
        raise ControllerError(f"seed 不能为负: {seed!r}")
    return seed


def parse_seed_arg(value) -> list:
    if value is None:
        return None
    parts = [p.strip() for p in str(value).split(",")]
    if not parts or any(p == "" for p in parts):
        raise ControllerError(f"--seeds 格式非法: {value!r}（应为逗号分隔的十进制整数）")
    out = []
    for p in parts:
        if not re.fullmatch(r"[0-9]+", p):
            raise ControllerError(f"--seeds 含非整数值: {p!r}")
        out.append(validate_seed(int(p)))
    return out


def validate_seeds(seeds, allow_empty=False) -> list:
    if not isinstance(seeds, list) or (not seeds and not allow_empty):
        raise ControllerError(f"seeds 必须是非空 int 列表，收到: {seeds!r}")
    out = [validate_seed(s) for s in seeds]
    if len(set(out)) != len(out):
        raise ControllerError(f"seeds 含重复值: {out}")
    return out


def validate_mode(mode) -> str:
    if not isinstance(mode, str) or mode not in ALLOWED_MODES:
        raise ControllerError(f"mode 不在白名单 {list(ALLOWED_MODES)} 内: {mode!r}")
    return mode


def round_names(round_name: str, seeds) -> list:
    return [f"{round_name}-s{i + 1}" for i in range(len(seeds))]


def _template_apply(template: str, fields: dict) -> str:
    try:
        return template.format(**fields)
    except (KeyError, IndexError, ValueError) as e:
        raise ControllerError(
            f"模板非法: {template!r}: {e}（只允许占位符 {sorted(fields)}；shell 里的花括号需写成 {{{{ }}}} 或改用 G48_* 环境变量）"
        ) from e


def _candidate_paths(root: Path, templates, fields: dict) -> list:
    seen, out = set(), []
    for t in templates:
        if not t:
            continue
        rel = _template_apply(t, fields)
        if rel in seen:
            continue
        seen.add(rel)
        out.append(root / rel)
    return out


# --------------------------------------------------------------------------------------
# round 规格
# --------------------------------------------------------------------------------------

def round_file(root: Path, round_name: str) -> Path:
    return root / "controller" / "rounds" / f"{round_name}.json"


def build_round_spec(root: Path, round_name: str, mode: str, seeds, policy_rel=None,
                     policy_sha256=None, role="manual", control_of=None,
                     diagnostics=None, ablation_group=None, notes="") -> dict:
    validate_round_name(round_name)
    validate_mode(mode)
    seeds = validate_seeds(seeds)
    diag = copy.deepcopy(diagnostics) if isinstance(diagnostics, dict) else copy.deepcopy(DEFAULT_DIAGNOSTICS)
    return {
        "schema": SCHEMA_ROUND,
        "round": round_name,
        "mode": mode,
        "seeds": seeds,
        "names": round_names(round_name, seeds),
        "planned_spec": {
            "policy": policy_rel,
            "policy_sha256": policy_sha256,
            "role": role,
            "control_of": control_of,
            "ablation_group": ablation_group,
            "take_template": DEFAULT_TAKE_TEMPLATE,
            "review_template": DEFAULT_REVIEW_TEMPLATE,
            "diagnostics": diag,
            "planned_by": "controller/loop.py",
            "notes": notes,
        },
    }


def validate_round_spec(spec, expected_round=None) -> dict:
    if not isinstance(spec, dict):
        raise ControllerError("round 规格必须是 JSON 对象")
    rn = validate_round_name(spec.get("round"))
    if expected_round is not None and rn != expected_round:
        raise ControllerError(f"round 规格里的 round={rn!r} 与请求的 {expected_round!r} 不一致")
    validate_mode(spec.get("mode"))
    seeds = validate_seeds(spec.get("seeds"))
    names = round_names(rn, seeds)
    if "names" in spec and spec["names"] != names:
        raise ControllerError(f"round 规格 names 与 seeds 不一致: {spec.get('names')!r} != {names!r}")
    if "planned_spec" in spec and not isinstance(spec["planned_spec"], dict):
        raise ControllerError("planned_spec 必须是对象")
    return spec


def load_round(root: Path, round_name: str) -> dict:
    validate_round_name(round_name)
    path = round_file(root, round_name)
    if not path.is_file():
        raise ControllerError(f"round 规格不存在: {path}（先用 plan 生成）")
    spec = load_json(path)
    return validate_round_spec(spec, expected_round=round_name)


def _write_round_checked(root: Path, spec: dict, force: bool = False, dry_run: bool = False) -> dict:
    path = round_file(root, spec["round"])
    if path.is_file():
        try:
            existing = load_json(path)
        except ControllerError:
            existing = None
        if existing == spec:
            return {"round": spec["round"], "file": rel_to_root(root, path), "status": "unchanged"}
        if not force:
            raise ControllerError(
                f"round 规格已存在且内容不同: {path}；如确需覆盖请显式 --force（已有提交占位时仍会拒绝）")
    # 已发起过任何 seed 的 round 不允许被重新定义
    for name in spec["names"]:
        if (root / "logs" / f"{name}.submitted.json").exists():
            raise ControllerError(f"round {spec['round']} 已有提交占位 logs/{name}.submitted.json，拒绝重定义")
    if not dry_run:
        write_json(path, spec)
    return {"round": spec["round"], "file": rel_to_root(root, path),
            "status": "would_write" if dry_run else "written"}


def plan_round(root: Path, round_name: str, mode=None, seeds=None, policy=None,
               from_policy=None, force: bool = False, dry_run: bool = False) -> dict:
    """plan 子命令实现。from_policy 时按 policy.next_round_spec 生成候选臂 + 消融对照臂。"""
    validate_round_name(round_name)
    if from_policy:
        ppath = resolve_input_path(root, from_policy)
        policy_obj = load_json(ppath)
        policy_rel = rel_to_root(root, ppath)
        policy_sha = sha256_file(ppath)
        nrs = policy_obj.get("next_round_spec")
        if not isinstance(nrs, dict):
            hyp = policy_obj.get("hypothesis") or {}
            raise ControllerError(
                "该 policy 没有可执行的 next_round_spec（假设仍待离线验证/实现）："
                f"hypothesis.id={hyp.get('id')!r} status={hyp.get('status')!r}；"
                "请先完成 preconditions，再由代理用 plan --round NAME --mode MODE --seeds ... 显式定义 round")
        # 显式 --seeds 优先（例如下一轮换新 seed），否则用 policy 预注册的 seeds
        seeds = validate_seeds(seeds if seeds else nrs.get("seeds"))
        arms = nrs.get("arms")
        if not isinstance(arms, list) or not arms:
            arms = [{"role": "candidate", "round_suffix": "", "mode": nrs.get("mode")}]
        group = {}
        plans = []
        for arm in arms:
            if not isinstance(arm, dict):
                raise ControllerError("next_round_spec.arms 每项必须是对象")
            suffix = arm.get("round_suffix", "")
            if not isinstance(suffix, str) or (suffix and not re.fullmatch(r"-[a-z0-9-]+", suffix)):
                raise ControllerError(f"arms.round_suffix 非法: {suffix!r}")
            rname = round_name + suffix
            validate_round_name(rname)
            validate_mode(arm.get("mode"))
            group[arm.get("role", "arm")] = rname
            plans.append((rname, arm))
        candidate_round = round_name if any(a.get("role") == "candidate" for _, a in plans) else None
        report = []
        for rname, arm in plans:
            role = arm.get("role", "arm")
            control_of = candidate_round if (candidate_round and role != "candidate") else None
            spec = build_round_spec(
                root, rname, arm.get("mode"), seeds,
                policy_rel=policy_rel, policy_sha256=policy_sha, role=role,
                control_of=control_of, diagnostics=nrs.get("diagnostics"),
                ablation_group={"candidate": candidate_round, "arms": group},
                notes=f"由 {policy_rel} 的 next_round_spec 生成；hypothesis_id={nrs.get('hypothesis_id')}")
            report.append(_write_round_checked(root, spec, force=force, dry_run=dry_run))
        return {"from_policy": policy_rel, "policy_sha256": policy_sha, "rounds": report}

    if not mode or not seeds:
        raise ControllerError("plan 需要 --mode 与 --seeds，或使用 --from-policy")
    validate_mode(mode)
    seeds = validate_seeds(seeds)
    policy_rel, policy_sha = None, None
    if policy:
        ppath = resolve_input_path(root, policy)
        load_json(ppath)
        policy_rel = rel_to_root(root, ppath)
        policy_sha = sha256_file(ppath)
    spec = build_round_spec(root, round_name, mode, seeds, policy_rel=policy_rel,
                            policy_sha256=policy_sha, role="manual")
    res = _write_round_checked(root, spec, force=force, dry_run=dry_run)
    res["spec"] = spec
    return res


# --------------------------------------------------------------------------------------
# 评审记录校验 / reviewer 类型 / gate 推导（revise 与 review-check 都只信这里的重算结果）
# --------------------------------------------------------------------------------------

def validate_review_record(rec) -> list:
    """返回评审记录的结构性错误列表；空列表 = 可被考虑用于 PASS（仍需 evaluator 判 PASS）。

    比 tools/evaluate.py 更严格（不放松）：字符串布尔值、缺字段、非白名单取值、
    置信度缺失/低/未知/非字符串、confidence='false' 之类都不算有效。
    """
    if not isinstance(rec, dict):
        return ["review_record_missing_or_not_object"]
    errors = []
    for k in REVIEW_FIELDS:
        if k not in rec:
            errors.append(f"missing_review_field:{k}")
            continue
        v = rec[k]
        if not isinstance(v, str):
            errors.append(f"non_string_review_value:{k}:{type(v).__name__}")
        elif v not in REVIEW_VALUES:
            errors.append(f"invalid_review_value:{k}:{v!r}")
    conf = rec.get("confidence")
    if conf is None:
        errors.append("missing_confidence")
    elif not isinstance(conf, str) or conf not in ("high", "medium", "low", "unknown"):
        errors.append(f"invalid_confidence:{conf!r}")
    elif conf in ("low", "unknown"):
        errors.append(f"low_or_unknown_confidence:{conf}")
    return errors


def infer_reviewer_type(rec) -> str:
    """如实推断评审者类型：human / agent / model / unknown。显式 reviewer_type 优先。"""
    if not isinstance(rec, dict):
        return "unknown"
    if "reviewer_type" in rec:
        rt = rec.get("reviewer_type")
        if isinstance(rt, str) and rt in ("human", "agent", "model"):
            return rt
        return "unknown"
    text = rec.get("reviewer")
    if not isinstance(text, str):
        return "unknown"
    t = text.lower()
    neg_human = ("not a human", "not human", "non-human", "nonhuman", "非人类", "不是真人", "非真人", "不是人类")
    is_neg_human = any(x in t for x in neg_human)
    has_agent = any(x in t for x in ("agent", "autonomous", "代理"))
    if is_neg_human:
        return "agent" if has_agent else "unknown"
    if "model" in t and "human" not in t:
        return "model"
    if has_agent:
        return "agent"
    if "human" in t or "真人" in t:
        return "human"
    return "unknown"


def derive_seed_gate(seed: dict) -> dict:
    """从 seed 记录的 evaluate 块 + reviewer_type 重算 gate/失败键，不信任任何已存布尔摘要。"""
    seed = seed if isinstance(seed, dict) else {}
    ev = seed.get("evaluate") if isinstance(seed.get("evaluate"), dict) else {}
    verdict = ev.get("verdict")
    if verdict not in ("PASS", "FAIL", "ABSTAIN"):
        verdict = "ABSTAIN"
    review = ev.get("review") if isinstance(ev.get("review"), dict) else {}
    provided = review.get("provided") is True
    fields = review.get("fields") if isinstance(review.get("fields"), dict) else {}
    machine = ev.get("machine") if isinstance(ev.get("machine"), dict) else {}
    decoded = machine.get("decoded") is True
    frames = machine.get("decoded_frames")
    orange = machine.get("late_orange_candidate") is True
    video = seed.get("video") if isinstance(seed.get("video"), dict) else {}
    video_exists = video.get("exists", True) is True
    reviewer_type = seed.get("reviewer_type") if isinstance(seed.get("reviewer_type"), str) else "unknown"

    errors = list(seed.get("review_validation_errors") or [])
    if provided:
        rec = dict(fields)
        rec["confidence"] = review.get("confidence")
        for e in validate_review_record(rec):
            if e not in errors:
                errors.append(e)
    else:
        if not errors:
            errors.append("review_missing")
    rte = f"reviewer_type_unknown:{reviewer_type}"
    if reviewer_type not in REVIEWER_TYPES and rte not in errors:
        errors.append(rte)

    failure_keys = []
    if provided:
        failure_keys += [k for k in REVIEW_FIELDS if fields.get(k) == "fail"]
    if orange:
        failure_keys.append("late_orange_candidate")

    unknown_keys = []
    if not provided:
        unknown_keys.append("review_missing")
    else:
        unknown_keys += [k for k in REVIEW_FIELDS if fields.get(k) not in ("pass", "fail")]
    if not video_exists:
        unknown_keys.append("video_missing")
    elif not decoded or frames != REVIEW_FRAMES:
        unknown_keys.append("decode_incomplete")

    if verdict == "FAIL" or failure_keys:
        gate = "FAIL"
    elif (verdict == "PASS" and provided and not errors and decoded and frames == REVIEW_FRAMES
          and not orange and video_exists and all(fields.get(k) == "pass" for k in REVIEW_FIELDS)):
        gate = "PASS"
    else:
        gate = "ABSTAIN"

    needs_agent_review = gate == "ABSTAIN" and (not provided or bool(errors))
    needs_fix = gate == "ABSTAIN" and (not video_exists or not decoded or frames != REVIEW_FRAMES)

    return {
        "gate": gate,
        "verdict": verdict,
        "failure_keys": failure_keys,
        "unknown_keys": unknown_keys,
        "review_errors": errors,
        "needs_agent_review": bool(needs_agent_review),
        "needs_fix": bool(needs_fix),
        "review_provided": provided,
        "fields": fields,
    }


def summarize_seed_entry(entry: dict) -> dict:
    """把一个 seed 记录的派生摘要字段刷新为重算结果。"""
    d = derive_seed_gate(entry)
    entry["verdict"] = d["verdict"]
    entry["gate_status"] = d["gate"]
    entry["failure_keys"] = d["failure_keys"]
    entry["unknown_keys"] = d["unknown_keys"]
    entry["needs_agent_review"] = d["needs_agent_review"]
    entry["needs_fix"] = d["needs_fix"]
    entry["review_validation_errors"] = d["review_errors"]
    return entry


def _ordered_union(lists, order) -> list:
    seen = []
    for lst in lists:
        for k in lst:
            if k not in seen:
                seen.append(k)
    ordered = [k for k in order if k in seen]
    ordered += [k for k in seen if k not in ordered]
    return ordered


def derive_round_facts(evidence: dict) -> dict:
    """从 evidence.seed_results 重算整轮事实；忽略顶层 round_pass/round_verdict 等摘要。"""
    entries = evidence.get("seed_results") if isinstance(evidence, dict) else None
    if not isinstance(entries, list) or not entries:
        return {
            "per_seed": [], "seed_gates": {}, "all_pass": False, "any_fail": False, "any_abstain": True,
            "failure_keys": [], "unknown_keys": ["seed_results_missing"], "unknown_seeds": [],
            "failed_seed_count": 0, "abstain_seed_count": 0, "pass_seed_count": 0,
            "round_pass": False, "round_verdict": "ABSTAIN",
        }
    per_seed, gates = [], {}
    all_fail, all_unknown = [], []
    n_pass = n_fail = n_abs = 0
    unknown_seeds = []
    for i, e in enumerate(entries):
        d = derive_seed_gate(e)
        name = e.get("name") if isinstance(e, dict) and e.get("name") else f"seed#{i + 1}"
        gate = d["gate"]
        if gate == "PASS":
            n_pass += 1
        elif gate == "FAIL":
            n_fail += 1
        else:
            n_abs += 1
            unknown_seeds.append(name)
        gates[name] = gate
        per_seed.append({"name": name, "seed": e.get("seed"), "gate_status": gate,
                         "failure_keys": d["failure_keys"], "unknown_keys": d["unknown_keys"]})
        all_fail += d["failure_keys"]
        all_unknown += d["unknown_keys"]
    all_pass = n_pass == len(entries) and len(entries) > 0
    any_fail = n_fail > 0
    any_abstain = n_abs > 0
    round_pass = bool(all_pass)
    round_verdict = "PASS" if round_pass else ("FAIL" if any_fail else "ABSTAIN")
    return {
        "per_seed": per_seed,
        "seed_gates": gates,
        "all_pass": all_pass,
        "any_fail": any_fail,
        "any_abstain": any_abstain,
        "failure_keys": _ordered_union([all_fail], FAILURE_KEY_ORDER),
        "unknown_keys": _ordered_union([all_unknown], UNKNOWN_KEY_ORDER + ["reviewer_type_unknown", "seed_results_missing"]),
        "unknown_seeds": unknown_seeds,
        "failed_seed_count": n_fail,
        "abstain_seed_count": n_abs,
        "pass_seed_count": n_pass,
        "round_pass": round_pass,
        "round_verdict": round_verdict,
    }


# --------------------------------------------------------------------------------------
# 诊断事实（脉冲响应表 / adapter 留出 / encoder 留出）——只用于路由 revise 规则
# --------------------------------------------------------------------------------------

def _load_json_with_sha(root: Path, rel):
    p = resolve_input_path(root, rel)
    if not p.is_file():
        return None, None, rel
    raw = p.read_bytes()
    try:
        return json.loads(raw.decode("utf-8")), sha256_bytes(raw), rel_to_root(root, p)
    except Exception:  # noqa: BLE001
        return None, sha256_bytes(raw), rel_to_root(root, p)


def load_diagnostics(root: Path, diag_paths) -> dict:
    out = {}
    if not isinstance(diag_paths, dict):
        return out
    p = diag_paths.get("pulse_mapping")
    if p:
        obj, sha, rel = _load_json_with_sha(root, p)
        if isinstance(obj, dict) and isinstance(obj.get("summary"), dict):
            s = obj["summary"]
            out["temporal_mapping"] = {
                "nonuniform": s.get("nonuniform") is True,
                "trailing_collapse": s.get("trailing_frames_103_106_only_cell31") is True,
                "frame0_covers_cells_0_to_4": s.get("frame0_influences_cells0_to_4") is True,
                "probe_count": obj.get("probe_count"),
                "latent_cells": obj.get("latent_cells"),
                "source": rel,
                "source_sha256": sha,
            }
        else:
            out["temporal_mapping"] = {"error": "pulse_source_missing_or_unreadable", "source": rel, "source_sha256": sha}

    p = diag_paths.get("adapter_meta")
    if p:
        obj, sha, rel = _load_json_with_sha(root, p)
        val = obj.get("validation") if isinstance(obj, dict) else None
        if isinstance(val, dict):
            def _nums(rows, key):
                return [float(r[key]) for r in (rows or []) if isinstance(r, dict) and _is_num(r.get(key))]
            hv, tv, hx = _nums(val.get("holdout"), "v_cos"), _nums(val.get("train"), "v_cos"), _nums(val.get("holdout"), "x0_rmse")
            if hv or hx:
                weak = bool((hv and max(hv) < 0.70) or (hx and max(hx) > 1.0))
                out["adapter"] = {
                    "holdout_v_cos_min": min(hv) if hv else None,
                    "holdout_v_cos_max": max(hv) if hv else None,
                    "holdout_x0_rmse_max": max(hx) if hx else None,
                    "train_v_cos_max": max(tv) if tv else None,
                    "holdout_weak": weak,
                    "threshold_note": "holdout_weak = holdout v_cos_max < 0.70 或 holdout x0_rmse_max > 1.0（路由规则的诊断阈值，不是验收阈值）",
                    "source": rel,
                    "source_sha256": sha,
                }
            else:
                out["adapter"] = {"error": "adapter_validation_empty", "source": rel, "source_sha256": sha}
        else:
            out["adapter"] = {"error": "adapter_source_missing_or_unreadable", "source": rel, "source_sha256": sha}

    p = diag_paths.get("encoder_meta")
    if p:
        obj, sha, rel = _load_json_with_sha(root, p)
        oa = obj.get("owner_accuracy") if isinstance(obj, dict) else None
        if isinstance(oa, dict) and isinstance(oa.get("holdout"), dict):
            ho, tr = oa["holdout"], oa.get("train") or {}
            fg, iou, energy = ho.get("fg_owner_acc"), ho.get("iou_vault"), ho.get("energy")
            weak = bool((_is_num(fg) and fg < 0.70) or (_is_num(iou) and iou < 0.50))
            out["encoder"] = {
                "holdout_fg_owner_acc": fg if _is_num(fg) else None,
                "holdout_iou_vault": iou if _is_num(iou) else None,
                "holdout_energy": energy if _is_num(energy) else None,
                "train_owner_acc": tr.get("owner_acc") if _is_num(tr.get("owner_acc")) else None,
                "holdout_weak": weak,
                "threshold_note": "holdout_weak = holdout fg_owner_acc < 0.70 或 holdout iou_vault < 0.50（路由规则的诊断阈值，不是验收阈值）",
                "source": rel,
                "source_sha256": sha,
            }
        else:
            out["encoder"] = {"error": "encoder_source_missing_or_unreadable", "source": rel, "source_sha256": sha}
    return out


# --------------------------------------------------------------------------------------
# submit
# --------------------------------------------------------------------------------------

def _open_placeholder(path: Path, payload: dict) -> None:
    """原子占位：O_EXCL 创建，已存在直接抛错。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as e:
        raise ControllerError(f"已有提交占位，拒绝重复提交: {path}") from e
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(dump_json(payload))


def submit_round(root: Path, round_name: str, mode: str, dry_run: bool = False,
                 gpu=None, submit_cmd=None, settle_seconds=None) -> dict:
    spec = load_round(root, round_name)
    validate_mode(mode)
    if spec["mode"] != mode:
        raise ControllerError(f"--mode={mode!r} 与 round {round_name} 规格里的 mode={spec['mode']!r} 不一致")
    seeds = spec["seeds"]
    names = round_names(round_name, seeds)
    logs = root / "logs"
    placeholders = [logs / f"{name}.submitted.json" for name in names]
    existing = [str(p.relative_to(root)) for p in placeholders if p.exists()]
    if existing:
        raise ControllerError(f"以下 seed 已有提交占位，整批拒绝重复提交: {existing}")
    template = submit_cmd if submit_cmd is not None else os.environ.get("G48_SUBMIT_CMD")
    if not template:
        if not dry_run:
            raise ControllerError("未设置 G48_SUBMIT_CMD（启动命令模板）；只做计划请加 --dry-run")
        template = ""
    gpu = gpu if gpu is not None else os.environ.get("G48_GPU", "0")
    if settle_seconds is None:
        try:
            settle_seconds = float(os.environ.get("G48_SUBMIT_SETTLE_SECONDS", "0.2"))
        except ValueError:
            settle_seconds = 0.2
    warn = None if mode in STOCK_RUN48_MODES else (
        f"mode {mode!r} 在控制器白名单内，但 stock h3/run48.sh 不认它；"
        "请确保 G48_SUBMIT_CMD 包装器/启动脚本实现了该 mode，否则启动会失败")
    report = []
    for i, seed in enumerate(seeds):
        name = names[i]
        fields = {"gpu": gpu, "name": name, "mode": mode, "seed": seed, "round": round_name}
        placeholder = placeholders[i]
        if dry_run:
            expanded = _template_apply(template, fields) if template else None
            report.append({"name": name, "seed": seed, "mode": mode, "dry_run": True,
                           "would_submit": True, "launcher_support_warning": warn,
                           "expanded_command": expanded})
            continue
        expanded = _template_apply(template, fields)
        payload = {
            "schema": "g48-submit/1",
            "round": round_name, "name": name, "seed": seed, "mode": mode, "gpu": gpu,
            "state": "launching",
            "launched_at": now_iso(),
            "command_template": template,
            "command_template_sha256": sha256_bytes(template.encode("utf-8")),
            "expanded_command_sha256": sha256_bytes(expanded.encode("utf-8")),
            "submit_cwd": str(root),
            "launcher_support_warning": warn,
        }
        _open_placeholder(placeholder, payload)
        env = dict(os.environ)
        env.update({"G48_GPU": str(gpu), "G48_NAME": name, "G48_MODE": mode,
                    "G48_SEED": str(seed), "G48_ROUND": round_name})
        started = time.time()
        try:
            log_path = logs / f"{name}.submit.log"
            logs.mkdir(parents=True, exist_ok=True)
            logf = open(log_path, "ab")
            proc = subprocess.Popen(expanded, shell=True, executable="/bin/bash", cwd=str(root),
                                    env=env, stdin=subprocess.DEVNULL, stdout=logf, stderr=subprocess.STDOUT,
                                    start_new_session=True)
            logf.close()
            pid = proc.pid
            if settle_seconds > 0:
                time.sleep(settle_seconds)
            rc = proc.poll()
            if rc is None:
                status = "running"
            elif rc == 0:
                status = "exited_ok"
            else:
                status = "failed"
            payload.update({
                "state": status,
                "pid": pid,
                "launch_returncode": rc,
                "launch_wait_seconds": round(time.time() - started, 3),
                "submit_log": rel_to_root(root, log_path),
                "self_check": {
                    "placeholder_written": placeholder.is_file(),
                    "process_started": bool(pid and pid > 0),
                    "pid_positive": bool(pid and pid > 0),
                    "status_after_settle": status,
                },
                "updated_at": now_iso(),
            })
        except Exception as e:  # noqa: BLE001
            payload.update({"state": "failed", "pid": None, "launch_returncode": None,
                            "launch_error": f"{type(e).__name__}: {e}",
                            "self_check": {"placeholder_written": placeholder.is_file(), "process_started": False},
                            "updated_at": now_iso()})
            write_json(placeholder, payload)
            raise ControllerError(f"启动 {name} 失败（占位文件保留，不自动删除）: {e}") from e
        write_json(placeholder, payload)
        report.append(payload)
    return {"round": round_name, "mode": mode, "dry_run": bool(dry_run), "seeds": seeds, "names": names,
            "count": len(report), "launcher_support_warning": warn, "submissions": report}


# --------------------------------------------------------------------------------------
# collect
# --------------------------------------------------------------------------------------

def default_evaluate_fn(root: Path):
    path = root / "tools" / "evaluate.py"
    if not path.is_file():
        raise ControllerError(f"冻结评价器不存在: {path}")
    spec = importlib.util.spec_from_file_location("g48_frozen_evaluate", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)  # 可能因缺 numpy 失败；如实抛给调用方
    return mod.evaluate


def default_probe_fn(path):
    p = Path(path)
    if not p.is_file():
        return {"error": "missing"}
    cmd = ["ffprobe", "-v", "error", "-select_streams", "v:0",
           "-show_entries", "stream=width,height,r_frame_rate,nb_frames", "-of", "json", str(p)]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=120)
    except FileNotFoundError:
        return {"error": "ffprobe_not_found"}
    except subprocess.TimeoutExpired:
        return {"error": "ffprobe_timeout"}
    if r.returncode != 0:
        return {"error": "ffprobe_failed", "stderr": r.stderr.decode(errors="replace")[:200]}
    try:
        streams = json.loads(r.stdout.decode() or "{}").get("streams", [])
    except Exception:  # noqa: BLE001
        streams = []
    if not streams:
        return {"error": "no_video_stream"}
    s = streams[0]
    meta = {"width": int(s.get("width", 0) or 0), "height": int(s.get("height", 0) or 0),
            "fps": s.get("r_frame_rate"), "container_frames": s.get("nb_frames")}
    nf = meta["container_frames"]
    if not isinstance(nf, str) or not nf.isdigit():
        cmd2 = ["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
                "-show_entries", "stream=nb_read_frames", "-of", "json", str(p)]
        try:
            r2 = subprocess.run(cmd2, capture_output=True, timeout=300)
            if r2.returncode == 0:
                st2 = json.loads(r2.stdout.decode() or "{}").get("streams", [])
                if st2:
                    meta["counted_frames"] = st2[0].get("nb_read_frames")
        except Exception:  # noqa: BLE001
            pass
    return meta


def read_frozen_evaluator(root: Path) -> dict:
    """用 AST 读取 tools/evaluate.py 的 FROZEN 字面量（不需要 import numpy）。"""
    path = root / "tools" / "evaluate.py"
    if not path.is_file():
        raise ControllerError(f"冻结评价器不存在: {path}")
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == "FROZEN":
                    return ast.literal_eval(node.value)
    raise ControllerError(f"无法从 {path} 解析 FROZEN")


def _load_review_for(root: Path, round_name: str, name: str, review_template: str, fields: dict) -> dict:
    templates = [review_template] + [t for t in FALLBACK_REVIEW_TEMPLATES if t != review_template]
    for p in _candidate_paths(root, templates, fields):
        if not p.is_file():
            continue
        raw = p.read_bytes()
        fsha = sha256_bytes(raw)
        rel = rel_to_root(root, p)
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            return {"file": {"path": rel, "sha256": fsha}, "record": None, "error": f"review_json_invalid:{e}"}
        rec = None
        if isinstance(data, dict) and name in data and isinstance(data[name], dict):
            rec = data[name]
        elif isinstance(data, dict) and any(k in data for k in (*REVIEW_FIELDS, "reviewer", "blinded_id", "reviewer_type", "confidence")):
            rec = data
        return {"file": {"path": rel, "sha256": fsha}, "record": rec, "error": None if rec is not None else "review_record_missing"}
    return {"file": None, "record": None, "error": "review_file_missing"}


def _norm_eval_result(res, video_rel: str) -> dict:
    out = copy.deepcopy(res) if isinstance(res, dict) else {}
    out["video"] = video_rel
    if out.get("verdict") not in ("PASS", "FAIL", "ABSTAIN"):
        out["verdict"] = "ABSTAIN"
    if not isinstance(out.get("reasons"), list):
        out["reasons"] = []
    if not isinstance(out.get("machine"), dict):
        out["machine"] = {}
    if not isinstance(out.get("review"), dict):
        out["review"] = {"provided": False}
    return out


def collect_round(root: Path, round_name: str, dry_run: bool = False,
                  evaluate_fn=None, probe_fn=None) -> dict:
    """回收 round 的每个 seed：查找成片/评审 → 哈希 → ffprobe → evaluate → 写 evidence。"""
    spec = load_round(root, round_name)
    mode = spec["mode"]
    seeds = spec["seeds"]
    names = round_names(round_name, seeds)
    planned = spec.get("planned_spec") or {}

    take_template = os.environ.get("G48_TAKE_TEMPLATE") or planned.get("take_template") or DEFAULT_TAKE_TEMPLATE
    review_template = os.environ.get("G48_REVIEW_TEMPLATE") or planned.get("review_template") or DEFAULT_REVIEW_TEMPLATE

    if probe_fn is None:
        probe_fn = default_probe_fn
    if evaluate_fn is None:
        evaluate_fn = default_evaluate_fn(root)

    entries = []
    for i, seed in enumerate(seeds):
        name = names[i]
        fields = {"name": name, "round": round_name, "seed": seed, "index": i + 1, "mode": mode}
        templates = [take_template] + [t for t in FALLBACK_TAKE_TEMPLATES if t != take_template]
        candidates = _candidate_paths(root, templates, fields)
        video_abs = next((p for p in candidates if p.is_file()), candidates[0])
        video_exists = video_abs.is_file()
        video_rel = rel_to_root(root, video_abs)
        vsha, vbytes = (sha256_file(video_abs), video_abs.stat().st_size) if video_exists else (None, None)
        if video_exists:
            if probe_fn is default_probe_fn:
                probe = default_probe_fn(video_abs)
            else:
                probe = probe_fn(video_abs)
        else:
            probe = {"error": "missing"}
        if not isinstance(probe, dict):
            probe = {"error": "probe_fn_returned_non_dict"}

        review = _load_review_for(root, round_name, name, review_template, fields)
        rec = review["record"]
        reviewer_type = infer_reviewer_type(rec) if isinstance(rec, dict) else "unknown"
        review_errors = validate_review_record(rec) if isinstance(rec, dict) else ["review_missing"]
        review_obj = {name: rec} if isinstance(rec, dict) else None

        try:
            raw_res = evaluate_fn(str(video_abs), review_obj, name)
        except Exception as e:  # noqa: BLE001
            raw_res = {"verdict": "ABSTAIN",
                       "reasons": [f"evaluate_raised:{type(e).__name__}:{e}"],
                       "machine": {"decoded": False}, "review": {"provided": False}}
        ev = _norm_eval_result(raw_res, video_rel)

        entry = {
            "seed": seed,
            "name": name,
            "video": {"path": video_rel, "exists": bool(video_exists), "sha256": vsha, "bytes": vbytes},
            "probe": probe,
            "review_file": review["file"],
            "review_record_sha256": canonical_sha(rec) if isinstance(rec, dict) else None,
            "reviewer_type": reviewer_type,
            "evaluate": ev,
            "review_validation_errors": review_errors,
        }
        summarize_seed_entry(entry)
        entries.append(entry)

    facts = derive_round_facts({"seed_results": entries})
    diagnostics = load_diagnostics(root, planned.get("diagnostics"))

    # 绑定：代码、评价器、policy、round 规格
    code_path = root / "controller" / "loop.py"
    if not code_path.is_file():
        code_path = Path(__file__).resolve()
        code_rel = "controller/loop.py"
    else:
        code_rel = "controller/loop.py"
    evaluator_path = root / "tools" / "evaluate.py"
    if not evaluator_path.is_file():
        raise ControllerError(f"冻结评价器不存在，无法绑定: {evaluator_path}")
    policy_binding = None
    if planned.get("policy"):
        pp = resolve_input_path(root, planned["policy"])
        if pp.is_file():
            policy_binding = {"path": rel_to_root(root, pp), "sha256": sha256_file(pp)}
    review_files = {e["review_file"]["path"]: e["review_file"]["sha256"] for e in entries if e.get("review_file")}

    evidence = {
        "schema": SCHEMA_EVIDENCE,
        "round": round_name,
        "mode": mode,
        "seeds": seeds,
        "names": names,
        "seed_results": entries,
        "per_seed_gate": facts["seed_gates"],
        "failed_seed_count": facts["failed_seed_count"],
        "abstain_seed_count": facts["abstain_seed_count"],
        "pass_seed_count": facts["pass_seed_count"],
        "failure_keys_union": facts["failure_keys"],
        "unknown_keys_union": facts["unknown_keys"],
        "reviewer_types": sorted({e["reviewer_type"] for e in entries}),
        "round_pass": facts["round_pass"],
        "round_verdict": facts["round_verdict"],
        "diagnostics": diagnostics,
        "registry": {
            "take_template": take_template,
            "review_template": review_template,
            "evaluator": "tools/evaluate.py::evaluate(video, review, review_id=name)",
            "note": "evidence 的 evaluate 块是冻结评价器输出的副本，仅把 video 字段规范化为相对 round root 的路径",
        },
        "binding": {
            "code": {"path": code_rel, "sha256": sha256_file(code_path)},
            "evaluator": {"path": "tools/evaluate.py", "sha256": sha256_file(evaluator_path)},
            "policy": policy_binding,
            "round_spec": {"path": rel_to_root(root, round_file(root, round_name)),
                           "sha256": sha256_file(round_file(root, round_name))},
            "review_files": review_files,
        },
    }
    out_path = root / "evidence" / f"round-{round_name}.json"
    if not dry_run:
        write_json(out_path, evidence)
    return {"evidence": evidence, "evidence_file": rel_to_root(root, out_path), "written": not dry_run,
            "round_pass": facts["round_pass"], "round_verdict": facts["round_verdict"],
            "per_seed_gate": facts["seed_gates"], "failure_keys_union": facts["failure_keys"]}


# --------------------------------------------------------------------------------------
# review-check
# --------------------------------------------------------------------------------------

def _check(checks: list, name: str, ok: bool, detail="") -> bool:
    checks.append({"check": name, "ok": bool(ok), "detail": detail})
    return bool(ok)


def review_check(root: Path, round_name: str) -> dict:
    spec = load_round(root, round_name)
    checks, errors = [], []

    def add(name, ok, detail=""):
        _check(checks, name, ok, detail)
        if not ok:
            errors.append(f"{name}: {detail}")
        return ok

    ev_path = root / "evidence" / f"round-{round_name}.json"
    if not add("evidence_exists", ev_path.is_file(), rel_to_root(root, ev_path)):
        return {"ok": False, "round": round_name, "errors": errors, "checks": checks}
    try:
        evidence = load_json(ev_path)
    except ControllerError as e:
        add("evidence_json", False, str(e))
        return {"ok": False, "round": round_name, "errors": errors, "checks": checks}

    add("evidence_schema", evidence.get("schema") == SCHEMA_EVIDENCE, str(evidence.get("schema")))
    add("evidence_round", evidence.get("round") == round_name, f"{evidence.get('round')!r} vs {round_name!r}")
    add("evidence_mode", evidence.get("mode") == spec["mode"], f"{evidence.get('mode')!r} vs {spec['mode']!r}")
    add("evidence_seeds", evidence.get("seeds") == spec["seeds"], f"{evidence.get('seeds')!r} vs {spec['seeds']!r}")
    add("evidence_names", evidence.get("names") == round_names(round_name, spec["seeds"]),
        f"{evidence.get('names')!r}")

    binding = evidence.get("binding") if isinstance(evidence.get("binding"), dict) else {}
    # round 规格哈希（seed 被改也能发现）
    rb = binding.get("round_spec") if isinstance(binding.get("round_spec"), dict) else {}
    rf = round_file(root, round_name)
    add("binding_round_spec", bool(rb) and rb.get("sha256") == sha256_file(rf)
        and rb.get("path") == rel_to_root(root, rf),
        f"recorded={rb.get('sha256')} actual={sha256_file(rf)}")
    # 代码 sha
    cb = binding.get("code") if isinstance(binding.get("code"), dict) else {}
    cp = root / (cb.get("path") or "controller/loop.py")
    if not cp.is_file():
        cp = root / "controller" / "loop.py"
    add("binding_code", cp.is_file() and cb.get("sha256") == sha256_file(cp),
        f"recorded={cb.get('sha256')} actual={sha256_file(cp) if cp.is_file() else '<missing>'}")
    # 评价器 sha + FROZEN 一致性
    eb = binding.get("evaluator") if isinstance(binding.get("evaluator"), dict) else {}
    ep = root / (eb.get("path") or "tools/evaluate.py")
    add("binding_evaluator", ep.is_file() and eb.get("sha256") == sha256_file(ep),
        f"recorded={eb.get('sha256')} actual={sha256_file(ep) if ep.is_file() else '<missing>'}")
    try:
        frozen_now = read_frozen_evaluator(root)
    except Exception as e:  # noqa: BLE001
        frozen_now = None
        add("evaluator_frozen_readable", False, str(e))
    # policy 绑定（若记录）
    pb = binding.get("policy")
    if isinstance(pb, dict):
        pp = resolve_input_path(root, pb.get("path", ""))
        add("binding_policy", pp.is_file() and pb.get("sha256") == sha256_file(pp),
            f"recorded={pb.get('sha256')} actual={sha256_file(pp) if pp.is_file() else '<missing>'}")
    # 评审文件整体哈希
    rfiles = binding.get("review_files") if isinstance(binding.get("review_files"), dict) else {}
    for rel, sha in rfiles.items():
        rp = root / rel
        add(f"binding_review_file:{rel}", rp.is_file() and sha256_file(rp) == sha, f"recorded={sha}")
    for rel in (evidence.get("seed_results") or []) and [e["review_file"]["path"] for e in evidence["seed_results"] if e.get("review_file")]:
        add(f"binding_review_file_recorded:{rel}", rel in rfiles, "review_files 缺少该文件哈希")

    entries = evidence.get("seed_results") if isinstance(evidence.get("seed_results"), list) else []
    add("seed_results_count", len(entries) == len(spec["seeds"]), f"{len(entries)} vs {len(spec['seeds'])}")
    review_cache = {}
    for i, e in enumerate(entries):
        label = e.get("name") if isinstance(e, dict) else f"seed#{i + 1}"
        if not isinstance(e, dict):
            add(f"seed_entry:{label}", False, "not an object")
            continue
        add(f"seed_value:{label}", e.get("seed") == spec["seeds"][i] if i < len(spec["seeds"]) else False,
            f"recorded={e.get('seed')!r} spec={spec['seeds'][i] if i < len(spec['seeds']) else None!r}")
        add(f"seed_name:{label}", label == round_names(round_name, spec["seeds"])[i] if i < len(spec["seeds"]) else False, str(label))
        # 视频哈希
        v = e.get("video") if isinstance(e.get("video"), dict) else {}
        vp = root / (v.get("path") or "")
        if v.get("exists"):
            exists = vp.is_file()
            actual_sha = sha256_file(vp) if exists else None
            add(f"video_exists:{label}", exists, str(v.get("path")))
            add(f"video_sha256:{label}", exists and actual_sha == v.get("sha256"),
                f"recorded={v.get('sha256')} actual={actual_sha}")
            add(f"video_bytes:{label}", exists and vp.stat().st_size == v.get("bytes"),
                f"recorded={v.get('bytes')} actual={vp.stat().st_size if exists else None}")
        else:
            add(f"video_missing_recorded:{label}", not vp.is_file(), str(v.get("path")))
        # 评审文件 / 记录哈希
        rfile = e.get("review_file")
        if isinstance(rfile, dict):
            rp = root / (rfile.get("path") or "")
            ok = rp.is_file() and sha256_file(rp) == rfile.get("sha256")
            add(f"review_file_sha256:{label}", ok, f"recorded={rfile.get('sha256')} actual={sha256_file(rp) if rp.is_file() else '<missing>'}")
            if ok:
                if rfile["path"] not in review_cache:
                    try:
                        review_cache[rfile["path"]] = load_json(rp)
                    except ControllerError:
                        review_cache[rfile["path"]] = None
                data = review_cache[rfile["path"]]
                rec = None
                if isinstance(data, dict) and label in data and isinstance(data[label], dict):
                    rec = data[label]
                elif isinstance(data, dict) and any(k in data for k in (*REVIEW_FIELDS, "reviewer", "blinded_id", "reviewer_type", "confidence")):
                    rec = data
                add(f"review_record_sha256:{label}", isinstance(rec, dict) and canonical_sha(rec) == e.get("review_record_sha256"),
                    f"recorded={e.get('review_record_sha256')}")
                add(f"reviewer_type_binding:{label}", infer_reviewer_type(rec) == e.get("reviewer_type"),
                    f"recorded={e.get('reviewer_type')} inferred={infer_reviewer_type(rec)}")
                if isinstance(rec, dict):
                    # 证据内嵌的评审字段/评审者/置信度必须与实际 review 文件里的那条记录逐字段一致，
                    # 否则“引用真实文件 sha、却把评审结果改写成全 pass”的伪证会漏过哈希核对。
                    stored_rev = (e.get("evaluate") or {}).get("review") if isinstance(e.get("evaluate"), dict) else None
                    stored_rev = stored_rev if isinstance(stored_rev, dict) else {}
                    expect_fields = {k: rec.get(k) for k in REVIEW_FIELDS}
                    add(f"review_record_matches_evidence:{label}",
                        stored_rev.get("provided") is True
                        and stored_rev.get("fields") == expect_fields
                        and stored_rev.get("reviewer") == rec.get("reviewer")
                        and stored_rev.get("confidence") == rec.get("confidence")
                        and stored_rev.get("blinded_id") == rec.get("blinded_id"),
                        f"stored_fields={stored_rev.get('fields')} review_fields={expect_fields}")
                    add(f"review_validation_recompute:{label}",
                        e.get("review_validation_errors") == validate_review_record(rec),
                        f"stored={e.get('review_validation_errors')} recomputed={validate_review_record(rec)}")
        else:
            add(f"review_absent_consistent:{label}", e.get("reviewer_type") == "unknown" and
                not (e.get("evaluate") or {}).get("review", {}).get("provided", False),
                f"reviewer_type={e.get('reviewer_type')}")
        # 评审字段显式性 + gate 重算
        d = derive_seed_gate(e)
        add(f"gate_recompute:{label}", e.get("gate_status") == d["gate"],
            f"recorded={e.get('gate_status')!r} recomputed={d['gate']!r}")
        add(f"verdict_consistency:{label}", e.get("verdict") == (e.get("evaluate") or {}).get("verdict") == d["verdict"],
            f"recorded={e.get('verdict')!r} evaluate={(e.get('evaluate') or {}).get('verdict')!r}")
        add(f"failure_keys_recompute:{label}", e.get("failure_keys") == d["failure_keys"], f"{e.get('failure_keys')!r}")
        provided = d["review_provided"]
        if provided:
            fields = d["fields"]
            add(f"review_fields_explicit:{label}",
                all(isinstance(fields.get(k), str) and fields.get(k) in REVIEW_VALUES for k in REVIEW_FIELDS),
                f"{ {k: fields.get(k) for k in REVIEW_FIELDS} }")
        if d["gate"] == "PASS":
            add(f"pass_requires_evidence:{label}",
                provided and not d["review_errors"] and d["verdict"] == "PASS" and not d["failure_keys"]
                and d["fields"] and all(d["fields"].get(k) == "pass" for k in REVIEW_FIELDS),
                f"errors={d['review_errors']}")
        stored_eval = e.get("evaluate") if isinstance(e.get("evaluate"), dict) else {}
        if frozen_now is not None:
            add(f"evaluator_frozen:{label}", stored_eval.get("evaluator") == frozen_now,
                f"stored_version={(stored_eval.get('evaluator') or {}).get('version')!r} current_version={frozen_now.get('version')!r}")

    facts = derive_round_facts(evidence)
    rp = evidence.get("round_pass")
    add("round_pass_is_bool", type(rp) is bool, f"type={type(rp).__name__} value={rp!r}")
    add("round_pass_recompute", rp is True and facts["round_pass"] is True or (rp is False and facts["round_pass"] is False),
        f"recorded={rp!r} recomputed={facts['round_pass']!r}")
    add("round_verdict_recompute", evidence.get("round_verdict") == facts["round_verdict"],
        f"recorded={evidence.get('round_verdict')!r} recomputed={facts['round_verdict']!r}")
    add("per_seed_gate_recompute", evidence.get("per_seed_gate") == facts["seed_gates"], f"{facts['seed_gates']}")
    add("failure_keys_union_recompute", evidence.get("failure_keys_union") == facts["failure_keys"],
        f"recorded={evidence.get('failure_keys_union')!r} recomputed={facts['failure_keys']!r}")
    for label, gate in facts["seed_gates"].items():
        if gate not in ("PASS", "FAIL", "ABSTAIN"):
            add(f"gate_domain:{label}", False, str(gate))

    return {
        "ok": all(c["ok"] for c in checks),
        "round": round_name,
        "evidence_file": rel_to_root(root, ev_path),
        "evidence_sha256": sha256_file(ev_path),
        "round_pass": facts["round_pass"],
        "round_verdict": facts["round_verdict"],
        "per_seed_gate": facts["seed_gates"],
        "reviewer_types": evidence.get("reviewer_types"),
        "checks_total": len(checks),
        "checks_failed": sum(1 for c in checks if not c["ok"]),
        "errors": errors,
        "checks": checks,
    }


# --------------------------------------------------------------------------------------
# rule 引擎与 revise
# --------------------------------------------------------------------------------------

def _fact_get(facts, dotted: str):
    cur = facts
    for part in dotted.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return _MISSING
    return cur


def eval_cond(cond: dict, actual) -> bool:
    op = cond.get("op")
    want = cond.get("value")
    if op == "exists":
        return (actual is not _MISSING) == bool(want)
    if actual is _MISSING:
        return False
    if op == "eq":
        return type(actual) is type(want) and actual == want
    if op == "ne":
        return not (type(actual) is type(want) and actual == want)
    if op == "in":
        return isinstance(want, list) and any(type(x) is type(actual) and x == actual for x in want)
    if op == "not_in":
        return isinstance(want, list) and not any(type(x) is type(actual) and x == actual for x in want)
    if op == "contains_any":
        return isinstance(actual, list) and isinstance(want, list) and any(x in want for x in actual)
    if op == "contains_all":
        return isinstance(actual, list) and isinstance(want, list) and all(x in actual for x in want)
    if op == "not_contains_any":
        return isinstance(actual, list) and isinstance(want, list) and not any(x in want for x in actual)
    if op == "subset_of":
        return isinstance(actual, list) and isinstance(want, list) and all(x in want for x in actual)
    if op in ("gte", "lte", "gt", "lt"):
        if not (_is_num(actual) and _is_num(want)):
            return False
        if op == "gte":
            return actual >= want
        if op == "lte":
            return actual <= want
        if op == "gt":
            return actual > want
        return actual < want
    return False


def match_rule(rule: dict, facts: dict, failure_keys: list) -> tuple:
    """返回 (matched, trace)。trace 记录每条条件的实际值与结果，以及派生 addresses_failure_keys。"""
    conds = ((rule.get("when") or {}).get("all")) or []
    trace = []
    for c in conds:
        if not isinstance(c, dict) or "fact" not in c or "op" not in c:
            trace.append({"fact": "?", "op": "?", "ok": False, "actual": "<invalid_condition>"})
            return False, trace
        actual = _fact_get(facts, c["fact"])
        ok = eval_cond(c, actual)
        trace.append({"fact": c["fact"], "op": c["op"], "expected": c.get("value"),
                      "actual": _jsonable(actual), "ok": ok})
        if not ok:
            return False, trace
    then = rule.get("then") or {}
    match_keys = then.get("match_keys") or []
    addresses = [k for k in failure_keys if k in match_keys] if match_keys else list(failure_keys)
    if not addresses:
        trace.append({"fact": "addresses_failure_keys(derived)", "op": "non_empty_intersection_with_match_keys",
                      "expected": match_keys, "actual": [], "ok": False})
        return False, trace
    trace.append({"fact": "addresses_failure_keys(derived)", "op": "intersection_with_match_keys",
                  "expected": match_keys, "actual": addresses, "ok": True})
    return True, trace


def validate_next_mechanism(nm: dict, decision: str) -> None:
    if not isinstance(nm, dict):
        raise ControllerError("rule.then.next_mechanism 必须是对象")
    for k in ("family", "name", "mode", "algorithm", "hypothesis_id", "claims"):
        if not isinstance(nm.get(k), str) or not nm.get(k):
            raise ControllerError(f"rule.then.next_mechanism 缺少字符串字段 {k}")
    validate_mode(nm["mode"])
    abl = nm.get("ablation_required")
    if not isinstance(abl, list) or not abl:
        raise ControllerError("rule.then.next_mechanism.ablation_required 不能为空（必须给出同种子 zero/shuffle 反例对照）")
    ids = set()
    for a in abl:
        if not isinstance(a, dict) or a.get("id") not in ("zero", "shuffle"):
            raise ControllerError(f"ablation_required 每项需带 id in zero/shuffle: {a!r}")
        if a.get("same_seeds") is not True:
            raise ControllerError(f"ablation_required[{a.get('id')}] 必须 same_seeds=true")
        if a.get("mode") is not None:
            validate_mode(a["mode"])
        ids.add(a["id"])
    if not {"zero", "shuffle"} <= ids:
        raise ControllerError(f"ablation_required 必须同时包含 zero 与 shuffle，当前={sorted(ids)}")
    nrs = nm.get("next_round_spec")
    if nrs is not None:
        if not isinstance(nrs, dict):
            raise ControllerError("next_round_spec 必须是对象或 null")
        validate_mode(nrs.get("mode"))
        for arm in nrs.get("arms") or []:
            if not isinstance(arm, dict):
                raise ControllerError("next_round_spec.arms 每项必须是对象")
            validate_mode(arm.get("mode"))
    if decision == "switch_mechanism" and nrs is None:
        raise ControllerError("switch_mechanism 的 next_mechanism 必须给出可执行的 next_round_spec")


def latest_policy(root: Path):
    cdir = root / "controller"
    found = []
    if cdir.is_dir():
        for p in sorted(cdir.glob("policy-v*.json")):
            m = re.fullmatch(r"policy-v(\d+)\.json", p.name)
            if not m:
                continue
            data = load_json(p)
            if not isinstance(data, dict):
                raise ControllerError(f"policy 文件不是对象: {p}")
            found.append((int(m.group(1)), p, data))
    if not found:
        return None
    found.sort(key=lambda t: t[0])
    return found[-1]


def read_ledger(root: Path) -> list:
    p = root / "controller" / "policy_history.jsonl"
    if not p.is_file():
        return []
    entries = []
    for i, line in enumerate(p.read_text(encoding="utf-8").splitlines()):
        if not line.strip():
            continue
        try:
            entries.append(json.loads(line))
        except Exception as e:  # noqa: BLE001
            raise ControllerError(f"policy_history.jsonl 第 {i + 1} 行不是合法 JSON: {e}") from e
    return entries


def append_ledger(root: Path, entry: dict) -> None:
    p = root / "controller" / "policy_history.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")


def build_facts(evidence: dict, policy: dict) -> tuple:
    derived = derive_round_facts(evidence)
    mech = policy.get("mechanism") if isinstance(policy.get("mechanism"), dict) else {}
    facts = {
        "round": evidence.get("round"),
        "mode": evidence.get("mode"),
        "mechanism": {"family": mech.get("family"), "name": mech.get("name"), "mode": mech.get("mode")},
        "any_fail": derived["any_fail"],
        "any_abstain": derived["any_abstain"],
        "all_pass": derived["all_pass"],
        "round_verdict": derived["round_verdict"],
        "failure_keys": derived["failure_keys"],
        "failure_keys_count": len(derived["failure_keys"]),
        "unknown_keys": derived["unknown_keys"],
        "unknown_seed_count": derived["abstain_seed_count"],
        "failed_seed_count": derived["failed_seed_count"],
        "pass_seed_count": derived["pass_seed_count"],
        "seed_count": len(derived["per_seed"]),
        "diagnostics": evidence.get("diagnostics") if isinstance(evidence.get("diagnostics"), dict) else {},
    }
    return facts, derived


def _fixed_gates_summary() -> dict:
    return {"fixed_gates_sha256": canonical_sha(list(FIXED_GATES)), "fixed_gates_count": len(FIXED_GATES)}


def _base_summary(round_name, evidence_rel, ev_sha, decision, parent_version, parent_sha, derived) -> dict:
    return {
        "schema": SCHEMA_LEDGER,
        "round": round_name,
        "evidence_file": evidence_rel,
        "evidence_sha256": ev_sha,
        "decision": decision,
        "parent_version": parent_version,
        "parent_policy_sha256": parent_sha,
        "per_seed_gate": derived["seed_gates"],
        "failure_keys": derived["failure_keys"],
        "unknown_keys": derived["unknown_keys"],
        "claimed_success": False,
        "new_version": None,
        "new_policy_file": None,
        "new_policy_sha256": None,
    }


def _resolve_rule_set(policy: dict, nm: dict, matched_rule: dict) -> list:
    if nm.get("rules_key"):
        lib = policy.get("rule_library") or {}
        rules = lib.get(nm["rules_key"]) if isinstance(lib, dict) else None
        if not isinstance(rules, list) or not rules:
            raise ControllerError(f"next_mechanism.rules_key={nm['rules_key']!r} 在 rule_library 中不存在或为空")
        return copy.deepcopy(rules)
    if isinstance(nm.get("rules"), list) and nm["rules"]:
        return copy.deepcopy(nm["rules"])
    # 同族变体/置信度门控等：沿用当前规则表
    return copy.deepcopy(policy.get("rules") or [])


def _default_next_diagnostics(policy: dict, nm: dict) -> dict:
    nrs = nm.get("next_round_spec") if isinstance(nm.get("next_round_spec"), dict) else None
    if nrs and isinstance(nrs.get("diagnostics"), dict):
        return copy.deepcopy(nrs["diagnostics"])
    prev = policy.get("next_round_spec")
    if isinstance(prev, dict) and isinstance(prev.get("diagnostics"), dict):
        return copy.deepcopy(prev["diagnostics"])
    return copy.deepcopy(DEFAULT_DIAGNOSTICS)


def revise_round(root: Path, round_name=None, evidence_path=None, force: bool = False) -> dict:
    """读证据 + 最新 policy，按证据驱动规则改写策略；返回可做 golden 比对的 summary。"""
    if evidence_path is None:
        if not round_name:
            raise ControllerError("revise 需要 --round 或 --evidence")
        ev_path = root / "evidence" / f"round-{round_name}.json"
    else:
        ev_path = resolve_input_path(root, evidence_path)
    if not ev_path.is_file():
        raise ControllerError(f"证据文件不存在: {ev_path}")
    raw = ev_path.read_bytes()
    ev_sha = sha256_bytes(raw)
    try:
        evidence = json.loads(raw.decode("utf-8"))
    except Exception as e:  # noqa: BLE001
        raise ControllerError(f"证据 JSON 解析失败: {ev_path}: {e}") from e
    if not isinstance(evidence, dict):
        raise ControllerError("证据文件顶层必须是对象")
    ev_round = evidence.get("round")
    if round_name is not None and ev_round != round_name:
        raise ControllerError(f"证据 round={ev_round!r} 与 --round={round_name!r} 不一致")
    round_name = validate_round_name(ev_round)
    evidence_rel = rel_to_root(root, ev_path)

    pol = latest_policy(root)
    if pol is None:
        raise ControllerError("controller/policy-v*.json 不存在，无法 revise")
    parent_version, ppath, policy = pol
    parent_sha = sha256_file(ppath)
    parent_rel = rel_to_root(root, ppath)
    facts, derived = build_facts(evidence, policy)

    # 幂等：同一 evidence sha 已处理过 → 直接返回账本记录
    ledger = read_ledger(root)
    if not force:
        for e in ledger:
            if e.get("evidence_sha256") == ev_sha and e.get("round") == round_name:
                return dict(e, idempotent=True, no_new_policy=True)

    def finish(summary):
        append_ledger(root, summary)
        return dict(summary, idempotent=False, no_new_policy=summary.get("new_version") is None)

    # (1) PASS → confirm
    if derived["all_pass"]:
        nxt = parent_version + 1
        new_policy = copy.deepcopy(policy)
        new_policy["version"] = nxt
        new_policy["decision"] = "confirm"
        new_policy["mechanism"] = dict(policy.get("mechanism") or {}, status="confirmed_on_round")
        hyp = copy.deepcopy(policy.get("hypothesis") or {})
        hyp.update({"status": "confirmed_on_round", "claimed_success": True,
                    "confirmed_by_round": round_name, "confirmed_by_evidence_sha256": ev_sha,
                    "confirmed_by_evidence_file": evidence_rel})
        new_policy["hypothesis"] = hyp
        new_policy["lineage"] = {
            "version": nxt, "parent_version": parent_version, "parent_policy_sha256": parent_sha,
            "parent_policy_file": parent_rel, "evidence_sha256": ev_sha, "evidence_file": evidence_rel,
            "round": round_name, "rule_id": "confirm-pass",
        }
        new_policy["rule_trace"] = {
            "rule_id": "confirm-pass", "rule_description": "全部 seed 经重算均为 PASS → 记录 confirm，不切换机制",
            "matched_conditions": [{"fact": "all_pass", "op": "eq", "expected": True, "actual": True, "ok": True}],
            "facts_snapshot": facts, "per_seed_gate": derived["seed_gates"],
            "addresses_failure_keys": [], "unaddressed_failure_keys": [],
        }
        new_policy["fixed_gates"] = list(FIXED_GATES)
        new_policy["next_round_spec"] = None
        new_file = root / "controller" / f"policy-v{nxt}.json"
        if new_file.exists():
            raise ControllerError(f"policy 版本文件已存在，拒绝覆盖: {new_file}")
        write_json(new_file, new_policy)
        summary = _base_summary(round_name, evidence_rel, ev_sha, "confirm", parent_version, parent_sha, derived)
        mech = new_policy.get("mechanism") or {}
        summary.update({
            "rule_id": "confirm-pass", "rule_description": new_policy["rule_trace"]["rule_description"],
            "new_version": nxt, "new_policy_file": rel_to_root(root, new_file),
            "new_policy_sha256": sha256_file(new_file),
            "mechanism_family": mech.get("family"), "mechanism_name": mech.get("name"), "next_mode": mech.get("mode"),
            "hypothesis_id": hyp.get("id"), "hypothesis_status": "confirmed_on_round", "claimed_success": True,
            "addresses_failure_keys": [], "unaddressed_failure_keys": [],
            "ablation_required_ids": [a.get("id") for a in (hyp.get("ablation_required") or []) if isinstance(a, dict)],
            "ablation_required_modes": [a.get("mode") for a in (hyp.get("ablation_required") or []) if isinstance(a, dict)],
            "has_next_round_spec": False, "suggestion": None,
            **_fixed_gates_summary(),
        })
        return finish(summary)

    # (2) 任一 seed ABSTAIN/NEEDS_AGENT_REVIEW → 不自动改策略
    if derived["any_abstain"]:
        summary = _base_summary(round_name, evidence_rel, ev_sha, "needs_more_evidence", parent_version, parent_sha, derived)
        mech = policy.get("mechanism") or {}
        hyp = policy.get("hypothesis") or {}
        summary.update({
            "rule_id": None, "rule_description": None,
            "mechanism_family": mech.get("family"), "mechanism_name": mech.get("name"), "next_mode": mech.get("mode"),
            "hypothesis_id": hyp.get("id"), "hypothesis_status": "unchanged",
            "addresses_failure_keys": [], "unaddressed_failure_keys": [],
            "ablation_required_ids": [], "ablation_required_modes": [],
            "has_next_round_spec": False,
            "reason": "at_least_one_seed_abstain_or_needs_agent_review",
            "unknown_seeds": derived["unknown_seeds"],
            "suggestion": "collect_missing_review_or_fix_video_then_rerun_collect",
            "ledger_note": "ABSTAIN/NEEDS_AGENT_REVIEW 不触发机制切换，policy 不变",
            **_fixed_gates_summary(),
        })
        return finish(summary)

    # (3) 有已知 FAIL（且无 ABSTAIN）→ 跑证据驱动规则
    rule_evals = []
    matched_rule, matched_trace, matched_source = None, None, None
    for rule in (policy.get("rules") or []):
        ok, trace = match_rule(rule, facts, facts["failure_keys"])
        rid = rule.get("id") if isinstance(rule, dict) else None
        rule_evals.append({"rule_id": rid, "matched": ok, "trace": trace})
        if ok:
            matched_rule, matched_trace = rule, trace
            break
    # 证据驱动的规则扩充：固定规则无命中时，读取 controller/rule_packs/*.json
    # 中由代理基于真实失败证据写下的候选规则；只有完整命中者才能生成新 policy，并写入新版本规则表。
    if matched_rule is None:
        pack_dir = root / "controller" / "rule_packs"
        if pack_dir.is_dir():
            for rp in sorted(pack_dir.glob("*.json")):
                pack = load_json(rp)
                for rule in (pack.get("rules") or []):
                    if not isinstance(rule, dict):
                        continue
                    ok, trace = match_rule(rule, facts, facts["failure_keys"])
                    rule_evals.append({"rule_id": rule.get("id"), "matched": ok,
                                       "source": rel_to_root(root, rp), "trace": trace})
                    if ok and matched_rule is None:
                        matched_rule, matched_trace = rule, trace
                        matched_source = rel_to_root(root, rp)
                if matched_rule is not None:
                    break
    if matched_rule is None:
        summary = _base_summary(round_name, evidence_rel, ev_sha, "unresolved", parent_version, parent_sha, derived)
        mech = policy.get("mechanism") or {}
        hyp = policy.get("hypothesis") or {}
        summary.update({
            "rule_id": None, "rule_description": None,
            "mechanism_family": mech.get("family"), "mechanism_name": mech.get("name"), "next_mode": mech.get("mode"),
            "hypothesis_id": hyp.get("id"), "hypothesis_status": "unchanged",
            "addresses_failure_keys": [], "unaddressed_failure_keys": [],
            "ablation_required_ids": [], "ablation_required_modes": [],
            "has_next_round_spec": False,
            "reason": "no_rule_matched",
            "rule_evaluations": rule_evals,
            "suggestion": "agent_manual_decision_required",
            "ledger_note": "规则表无命中：不生成新 policy，不假装自动化成功，交由代理人工决定",
            **_fixed_gates_summary(),
        })
        return finish(summary)

    then = matched_rule.get("then") or {}
    decision = then.get("decision")
    if decision not in ("switch_mechanism", "targeted_hypothesis"):
        raise ControllerError(f"rule {matched_rule.get('id')!r} 的 then.decision 非法: {decision!r}")
    nm = copy.deepcopy(then.get("next_mechanism"))
    validate_next_mechanism(nm, decision)
    match_keys = then.get("match_keys") or []
    addresses = [k for k in facts["failure_keys"] if k in match_keys] if match_keys else list(facts["failure_keys"])
    unaddressed = [k for k in facts["failure_keys"] if k not in addresses]
    not_failed_targets = [k for k in match_keys if k not in facts["failure_keys"]]

    rules = _resolve_rule_set(policy, nm, matched_rule)
    if matched_source is not None and all(r.get("id") != matched_rule.get("id") for r in rules if isinstance(r, dict)):
        rules = list(rules) + [copy.deepcopy(matched_rule)]
    nxt = parent_version + 1
    nrs = copy.deepcopy(nm.get("next_round_spec")) if isinstance(nm.get("next_round_spec"), dict) else None
    if nrs is not None:
        nrs["seeds"] = list(evidence.get("seeds") or [s.get("seed") for s in (evidence.get("seed_results") or [])])
        validate_seeds(nrs["seeds"])
        nrs["same_seeds_as_round"] = round_name
        if not isinstance(nrs.get("arms"), list) or not nrs["arms"]:
            nrs["arms"] = [{"role": "candidate", "round_suffix": "", "mode": nm["mode"]}]
        nrs["diagnostics"] = _default_next_diagnostics(policy, nm)
        nrs["hypothesis_id"] = nm["hypothesis_id"]
        nrs["ablation_required_ids"] = [a.get("id") for a in nm["ablation_required"]]
    ablation_ids = [a.get("id") for a in nm["ablation_required"]]
    ablation_modes = [a.get("mode") for a in nm["ablation_required"]]

    hyp = {
        "id": nm["hypothesis_id"],
        "status": "pending_validation",
        "claimed_success": False,
        "mechanism_family": nm["family"],
        "mechanism_name": nm["name"],
        "mode": nm["mode"],
        "claims": nm["claims"],
        "preconditions": list(nm.get("preconditions") or []),
        "addresses_failure_keys": addresses,
        "ablation_required": nm["ablation_required"],
        "fixed_gates": list(FIXED_GATES),
        "from_round": round_name,
        "evidence_sha256": ev_sha,
    }
    new_policy = {
        "schema": SCHEMA_POLICY,
        "version": nxt,
        "policy_id": f"{re.sub(r'[^a-z0-9]+', '-', nm['name'].lower()).strip('-')}-v{nxt}",
        "decision": decision,
        "mechanism": {
            "family": nm["family"], "name": nm["name"], "mode": nm["mode"],
            "algorithm": nm["algorithm"], "status": "pending_validation",
            "description": nm.get("description", ""),
        },
        "hypothesis": hyp,
        "lineage": {
            "version": nxt, "parent_version": parent_version, "parent_policy_sha256": parent_sha,
            "parent_policy_file": parent_rel, "evidence_sha256": ev_sha, "evidence_file": evidence_rel,
            "round": round_name, "rule_id": matched_rule["id"],
        },
        "rule_trace": {
            "rule_id": matched_rule["id"],
            "rule_description": matched_rule.get("description"),
            "matched_conditions": matched_trace,
            "facts_snapshot": facts,
            "per_seed_gate": derived["seed_gates"],
            "addresses_failure_keys": addresses,
            "unaddressed_failure_keys": unaddressed,
            "target_failure_keys": match_keys,
            "not_failed_target_keys": not_failed_targets,
            "change": "mechanism_category" if decision == "switch_mechanism" else "hypothesis_refinement_within_family",
            "fixed_gates_unchanged": True,
        },
        "fixed_gates": list(FIXED_GATES),
        "rules": rules,
        "rule_library": {},
        "next_round_spec": nrs,
    }
    if matched_source is not None:
        new_policy["rule_trace"]["rule_source"] = matched_source
        new_policy["lineage"]["rule_source"] = matched_source
    new_file = root / "controller" / f"policy-v{nxt}.json"
    if new_file.exists():
        raise ControllerError(f"policy 版本文件已存在，拒绝覆盖: {new_file}")
    write_json(new_file, new_policy)
    summary = _base_summary(round_name, evidence_rel, ev_sha, decision, parent_version, parent_sha, derived)
    summary.update({
        "rule_id": matched_rule["id"], "rule_description": matched_rule.get("description"),
        "new_version": nxt, "new_policy_file": rel_to_root(root, new_file),
        "new_policy_sha256": sha256_file(new_file),
        "mechanism_family": nm["family"], "mechanism_name": nm["name"], "next_mode": nm["mode"],
        "hypothesis_id": nm["hypothesis_id"], "hypothesis_status": "pending_validation", "claimed_success": False,
        "addresses_failure_keys": addresses, "unaddressed_failure_keys": unaddressed,
        "not_failed_target_keys": not_failed_targets,
        "ablation_required_ids": ablation_ids, "ablation_required_modes": ablation_modes,
        "has_next_round_spec": nrs is not None, "suggestion": None,
        "mechanism_change": decision == "switch_mechanism",
        **_fixed_gates_summary(),
    })
    if matched_source is not None:
        summary["rule_source"] = matched_source
    if unaddressed:
        summary["unaddressed_note"] = "以下本轮失败键未被该规则的目标键覆盖，需另行处理: " + ",".join(unaddressed)
    return finish(summary)


# --------------------------------------------------------------------------------------
# replay（fixtures / evidence CSV）
# --------------------------------------------------------------------------------------

def scalar_eq(a, b) -> bool:
    return type(a) is type(b) and a == b


def subset_diff(expected, actual, path="") -> list:
    """返回 expected 与 actual 的差异列表；只检查 expected 出现的字段（列表要求整体相等）。"""
    diffs = []
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return [{"path": path or "$", "expected": expected, "actual": actual}]
        for k, v in expected.items():
            if k not in actual:
                diffs.append({"path": f"{path}.{k}" if path else k, "expected": v, "actual": "<missing>"})
            else:
                diffs.extend(subset_diff(v, actual[k], f"{path}.{k}" if path else k))
        return diffs
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(expected) != len(actual):
            return [{"path": path or "$", "expected": expected, "actual": actual}]
        for i, (e, a) in enumerate(zip(expected, actual)):
            diffs.extend(subset_diff(e, a, f"{path}[{i}]"))
        return diffs
    if not scalar_eq(expected, actual):
        return [{"path": path or "$", "expected": expected, "actual": actual}]
    return []


def _sandbox_from_fixtures(sroot: Path, fixtures_dir: Path, start_policy: dict) -> None:
    """准备临时沙箱：复制真实 controller/policy-v1.json 以及 case 指定的起始 policy。"""
    (sroot / "controller").mkdir(parents=True, exist_ok=True)
    real_v1 = DEFAULT_ROOT / "controller" / "policy-v1.json"
    if not real_v1.is_file():
        real_v1 = Path(__file__).resolve().parent / "policy-v1.json"
    target = start_policy.get("target", "controller/policy-v1.json")
    if start_policy.get("source") == "controller/policy-v1.json":
        src = real_v1
    else:
        src = fixtures_dir / Path(start_policy["source"]).name
    if not src.is_file():
        raise ControllerError(f"起始 policy 不存在: {src}")
    dst = sroot / target
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(src.read_bytes())
    # 若起始 policy 是 v2+，补一份 policy-v1.json 以便溯源（如果 v1 在真实 controller 存在）
    if target != "controller/policy-v1.json" and real_v1.is_file() and not (sroot / "controller" / "policy-v1.json").exists():
        (sroot / "controller" / "policy-v1.json").write_bytes(real_v1.read_bytes())
    (sroot / "evidence").mkdir(parents=True, exist_ok=True)


def replay_fixtures(fixtures_dir: Path, verbose: bool = False) -> dict:
    manifest_path = fixtures_dir / "manifest.json"
    if not manifest_path.is_file():
        raise ControllerError(f"fixtures manifest 不存在: {manifest_path}")
    manifest = load_json(manifest_path)
    results = []
    for case in manifest.get("cases", []):
        cid = case.get("id", "?")
        try:
            evidence = load_json(fixtures_dir / case["evidence"])
            expected_doc = load_json(fixtures_dir / case["expected"])
        except ControllerError as e:
            results.append({"case": cid, "matched": False, "diffs": [{"path": "$", "expected": "fixture", "actual": str(e)}]})
            continue
        with tempfile.TemporaryDirectory(prefix=f"g48-replay-{cid}-") as td:
            sroot = Path(td)
            _sandbox_from_fixtures(sroot, fixtures_dir, expected_doc.get("start_policy") or {})
            ev_dst = sroot / "evidence" / f"round-{evidence['round']}.json"
            ev_dst.parent.mkdir(parents=True, exist_ok=True)
            # 用规范 JSON 重写到沙箱（保持 fixture 内容不变即可，sha 与 fixture 字节一致）
            ev_dst.write_bytes((fixtures_dir / case["evidence"]).read_bytes())
            try:
                summary = revise_round(sroot, round_name=evidence["round"])
            except ControllerError as e:
                results.append({"case": cid, "matched": False, "diffs": [{"path": "$", "expected": "revise_ok", "actual": str(e)}]})
                continue
            diffs = subset_diff(expected_doc.get("expected") or {}, summary)
            golden_file = expected_doc.get("golden_policy_file")
            if golden_file and expected_doc.get("full_policy_equality"):
                try:
                    golden = load_json(fixtures_dir / golden_file)
                    actual_policy = load_json(sroot / summary["new_policy_file"]) if summary.get("new_policy_file") else None
                    diffs.extend(subset_diff(golden, actual_policy, "policy"))
                except Exception as e:  # noqa: BLE001
                    diffs.append({"path": "policy", "expected": golden_file, "actual": f"<error: {e}>"})
            results.append({
                "case": cid,
                "round": evidence["round"],
                "matched": len(diffs) == 0,
                "diff_count": len(diffs),
                "diffs": diffs[:20],
                "decision": summary.get("decision"),
                "rule_id": summary.get("rule_id"),
                "new_version": summary.get("new_version"),
                "new_policy_file": summary.get("new_policy_file"),
                "addresses_failure_keys": summary.get("addresses_failure_keys"),
                "hypothesis_id": summary.get("hypothesis_id"),
                "hypothesis_status": summary.get("hypothesis_status"),
                "claimed_success": summary.get("claimed_success"),
                "next_mode": summary.get("next_mode"),
                "mechanism_family": summary.get("mechanism_family"),
                "evidence_sha256": summary.get("evidence_sha256"),
            })
    return {"mode": "fixtures", "fixtures_dir": str(fixtures_dir), "total": len(results),
            "matched": sum(1 for r in results if r["matched"]), "ok": all(r["matched"] for r in results) if results else False,
            "results": results}


_CSV_BOOL_TRUE = ("true",)
_CSV_BOOL_FALSE = ("false",)


def _csv_bool(v):
    if v is None:
        return None
    s = str(v).strip().lower()
    if s in _CSV_BOOL_TRUE:
        return True
    if s in _CSV_BOOL_FALSE:
        return False
    return None


def evidence_from_csv(csv_path: Path) -> dict:
    """把扁平证据 CSV 还原成 evidence 结构（严格解析：bool 只认 'true'/'false'）。"""
    with csv_path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        raise ControllerError(f"证据 CSV 为空: {csv_path}")
    rounds = sorted({r["round"] for r in rows})
    if len(rounds) != 1:
        raise ControllerError(f"证据 CSV 只能包含一个 round，发现: {rounds}")
    round_name = validate_round_name(rows[0]["round"])
    mode = validate_mode(rows[0]["mode"])
    entries, seeds, names = [], [], []
    diag_tm, diag_ad, diag_en = {}, {}, {}
    for i, r in enumerate(rows):
        seed = validate_seed(int(str(r["seed"]).strip()))
        name = (r.get("name") or "").strip() or f"{round_name}-s{i + 1}"
        seeds.append(seed)
        names.append(name)
        fields = {k: (r.get(k) if r.get(k) is not None else "") for k in REVIEW_FIELDS}
        provided = any(isinstance(v, str) and v.strip() != "" for v in fields.values())
        verdict = str(r.get("verdict") or "ABSTAIN").strip()
        confidence = (r.get("confidence") or "").strip() or None
        reviewer_type = (r.get("reviewer_type") or "").strip() or "unknown"
        decoded = _csv_bool(r.get("machine_decoded"))
        if decoded is None:
            decoded = False
        frames_raw = (r.get("decoded_frames") or "").strip()
        frames = int(frames_raw) if re.fullmatch(r"[0-9]+", frames_raw) else None
        orange = _csv_bool(r.get("late_orange_candidate"))
        if orange is None:
            orange = False
        try:
            max_px = int(float(r.get("late_orange_max_px") or 0))
            peak = int(float(r.get("late_orange_peak_frame") or -1))
        except ValueError:
            max_px, peak = 0, -1
        rec = dict(fields)
        rec["confidence"] = confidence
        rec["reviewer"] = reviewer_type
        review_errors = validate_review_record(rec) if provided else ["review_missing"]
        ev = {
            "evaluator": {"version": "g48-eval-1"},
            "video": f"media/{name}-96.mp4",
            "machine": {"decoded": decoded, "decoded_frames": frames, "late_orange_max_px": max_px,
                        "late_orange_peak_frame": peak, "late_orange_candidate": orange},
            "review": ({"provided": True, "reviewer": reviewer_type, "fields": fields, "confidence": confidence}
                       if provided else {"provided": False}),
            "verdict": verdict,
            "reasons": [],
        }
        entry = {
            "seed": seed, "name": name,
            "video": {"path": f"media/{name}-96.mp4", "exists": True, "sha256": None, "bytes": None},
            "probe": {"width": None, "height": None, "fps": None, "container_frames": None},
            "review_file": None, "review_record_sha256": None,
            "reviewer_type": reviewer_type, "evaluate": ev,
            "review_validation_errors": review_errors,
        }
        summarize_seed_entry(entry)
        entries.append(entry)
        # 诊断列（可选）：只出现在 CSV 里才构造 diagnostics
        pn = _csv_bool(r.get("pulse_nonuniform"))
        if pn is not None:
            diag_tm["nonuniform"] = pn
        ah = _csv_bool(r.get("adapter_holdout_weak"))
        if ah is not None:
            diag_ad["holdout_weak"] = ah
        eh = _csv_bool(r.get("encoder_holdout_weak"))
        if eh is not None:
            diag_en["holdout_weak"] = eh
        if (r.get("encoder_holdout_fg_owner_acc") or "").strip():
            try:
                diag_en["holdout_fg_owner_acc"] = float(r["encoder_holdout_fg_owner_acc"])
            except ValueError:
                pass
    diagnostics = {}
    if diag_tm:
        diagnostics["temporal_mapping"] = diag_tm
    if diag_ad:
        diagnostics["adapter"] = diag_ad
    if diag_en:
        diagnostics["encoder"] = diag_en
    facts = derive_round_facts({"seed_results": entries})
    return {
        "schema": SCHEMA_EVIDENCE,
        "round": round_name, "mode": mode, "seeds": seeds, "names": names,
        "seed_results": entries,
        "per_seed_gate": facts["seed_gates"],
        "failed_seed_count": facts["failed_seed_count"],
        "abstain_seed_count": facts["abstain_seed_count"],
        "pass_seed_count": facts["pass_seed_count"],
        "failure_keys_union": facts["failure_keys"],
        "unknown_keys_union": facts["unknown_keys"],
        "reviewer_types": sorted({e["reviewer_type"] for e in entries}),
        "round_pass": facts["round_pass"], "round_verdict": facts["round_verdict"],
        "diagnostics": diagnostics,
        "provenance": {"source": str(csv_path), "kind": "evidence_csv_reconstruction"},
    }


def replay_evidence_csv(csv_path: Path, expected_path=None, start_policy=None) -> dict:
    evidence = evidence_from_csv(csv_path)
    with tempfile.TemporaryDirectory(prefix="g48-replay-csv-") as td:
        sroot = Path(td)
        (sroot / "controller").mkdir(parents=True, exist_ok=True)
        (sroot / "evidence").mkdir(parents=True, exist_ok=True)
        real_v1 = DEFAULT_ROOT / "controller" / "policy-v1.json"
        if not real_v1.is_file():
            real_v1 = Path(__file__).resolve().parent / "policy-v1.json"
        if start_policy:
            sp = resolve_input_path(DEFAULT_ROOT, start_policy)
            (sroot / "controller" / "policy-v1.json").write_bytes(sp.read_bytes())
            pol_for_name = sp
        else:
            (sroot / "controller" / "policy-v1.json").write_bytes(real_v1.read_bytes())
            pol_for_name = real_v1
        ev_dst = sroot / "evidence" / f"round-{evidence['round']}.json"
        write_json(ev_dst, evidence)
        try:
            summary = revise_round(sroot, round_name=evidence["round"])
        except ControllerError as e:
            return {"mode": "evidence_csv", "csv": str(csv_path), "matched": False,
                    "diffs": [{"path": "$", "expected": "revise_ok", "actual": str(e)}]}
        diffs = []
        if expected_path:
            expected_doc = load_json(resolve_input_path(DEFAULT_ROOT, expected_path))
            diffs = subset_diff(expected_doc.get("expected") or {}, summary)
        res = {
            "mode": "evidence_csv", "csv": str(csv_path), "round": evidence["round"],
            "start_policy": rel_to_root(DEFAULT_ROOT, pol_for_name),
            "matched": len(diffs) == 0, "diff_count": len(diffs), "diffs": diffs[:20],
            "decision": summary.get("decision"), "rule_id": summary.get("rule_id"),
            "new_version": summary.get("new_version"),
            "addresses_failure_keys": summary.get("addresses_failure_keys"),
            "hypothesis_id": summary.get("hypothesis_id"),
            "hypothesis_status": summary.get("hypothesis_status"),
            "claimed_success": summary.get("claimed_success"),
            "next_mode": summary.get("next_mode"),
            "mechanism_family": summary.get("mechanism_family"),
        }
    return res


# --------------------------------------------------------------------------------------
# status
# --------------------------------------------------------------------------------------

def status_report(root: Path) -> dict:
    ledger = read_ledger(root)
    policies = []
    cdir = root / "controller"
    if cdir.is_dir():
        for p in sorted(cdir.glob("policy-v*.json")):
            m = re.fullmatch(r"policy-v(\d+)\.json", p.name)
            if not m:
                continue
            try:
                data = load_json(p)
            except ControllerError:
                data = {}
            policies.append({"version": int(m.group(1)), "file": rel_to_root(root, p), "sha256": sha256_file(p),
                             "mechanism": data.get("mechanism"), "decision": data.get("decision"),
                             "hypothesis": data.get("hypothesis")})
    policies.sort(key=lambda x: x["version"])
    latest = policies[-1] if policies else None
    rounds = []
    rdir = root / "controller" / "rounds"
    if rdir.is_dir():
        for p in sorted(rdir.glob("*.json")):
            try:
                spec = load_json(p)
            except ControllerError:
                continue
            if not isinstance(spec, dict) or "round" not in spec:
                continue
            rn = spec.get("round")
            evp = root / "evidence" / f"round-{rn}.json"
            ev_summary = None
            if evp.is_file():
                try:
                    ev = load_json(evp)
                    facts = derive_round_facts(ev)
                    ev_summary = {"evidence_file": rel_to_root(root, evp), "evidence_sha256": sha256_file(evp),
                                  "round_verdict": facts["round_verdict"], "round_pass": facts["round_pass"],
                                  "per_seed_gate": facts["seed_gates"], "failure_keys": facts["failure_keys"]}
                except Exception as e:  # noqa: BLE001
                    ev_summary = {"evidence_file": rel_to_root(root, evp), "error": str(e)}
            names = spec.get("names") or round_names(rn, spec.get("seeds") or [])
            submitted = [n for n in names if (root / "logs" / f"{n}.submitted.json").is_file()]
            rounds.append({"round": rn, "mode": spec.get("mode"), "seeds": spec.get("seeds"),
                           "file": rel_to_root(root, p), "evidence": ev_summary, "submitted": submitted})
    return {"root": str(root), "latest_policy": latest, "policies": len(policies),
            "ledger_entries": len(ledger), "last_ledger_entry": ledger[-1] if ledger else None,
            "rounds": rounds}


def _print_status(rep: dict) -> None:
    print(f"root: {rep['root']}")
    lp = rep.get("latest_policy")
    if lp:
        mech = lp.get("mechanism") or {}
        hyp = lp.get("hypothesis") or {}
        print(f"最新 policy: v{lp['version']}  {lp['file']}  sha256={lp['sha256'][:16]}…")
        print(f"  mechanism: {mech.get('family')} / {mech.get('name')} / mode={mech.get('mode')} status={mech.get('status')}")
        print(f"  hypothesis: {hyp.get('id')} status={hyp.get('status')} claimed_success={hyp.get('claimed_success')}")
        print(f"  addresses_failure_keys: {hyp.get('addresses_failure_keys')}")
    else:
        print("最新 policy: <none>")
    print(f"policy 文件数: {rep['policies']}   账本条目数: {rep['ledger_entries']}")
    le = rep.get("last_ledger_entry")
    if le:
        print(f"最后一条账本: round={le.get('round')} decision={le.get('decision')} rule_id={le.get('rule_id')} new_version={le.get('new_version')}")
    if not rep.get("rounds"):
        print("rounds: <none>")
    for r in rep.get("rounds", []):
        ev = r.get("evidence")
        if ev:
            print(f"round {r['round']} (mode={r['mode']}, seeds={r['seeds']}): verdict={ev.get('round_verdict')} "
                  f"round_pass={ev.get('round_pass')} gates={ev.get('per_seed_gate')} submitted={len(r['submitted'])}/{len(r['seeds'] or [])}")
        else:
            print(f"round {r['round']} (mode={r['mode']}, seeds={r['seeds']}): evidence=<none> submitted={len(r['submitted'])}/{len(r['seeds'] or [])}")


# --------------------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="loop.py", description="G48 可重入控制程序（submit/collect/review-check/revise/replay/plan/status）")
    ap.add_argument("--root", default=None, help="G48 research 根目录（默认取 G48_ROOT 或 controller/..）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("plan", help="生成/校验 controller/rounds/<round>.json")
    p.add_argument("--round", required=True)
    p.add_argument("--mode", default=None)
    p.add_argument("--seeds", default=None, help="逗号分隔整数 seed，如 9653171,9653172,9653173")
    p.add_argument("--policy", default=None, help="把 policy 文件路径与 sha 记入 planned_spec")
    p.add_argument("--from-policy", default=None, help="按 policy.next_round_spec 生成候选臂 + 消融对照臂")
    p.add_argument("--force", action="store_true")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("submit", help="按 G48_SUBMIT_CMD 模板对每个 seed 实际发起生成并写占位")
    p.add_argument("--round", required=True)
    p.add_argument("--mode", required=True)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--gpu", default=None)

    p = sub.add_parser("collect", help="回收成片/评审并写 evidence/round-<round>.json")
    p.add_argument("--round", required=True)
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("review-check", help="用哈希重新核对证据绑定与 gate 重算")
    p.add_argument("--round", required=True)

    p = sub.add_parser("revise", help="按证据驱动规则改写 policy")
    p.add_argument("--round", default=None)
    p.add_argument("--evidence", default=None, help="证据 JSON 路径（默认 evidence/round-<round>.json）")
    p.add_argument("--force", action="store_true", help="忽略同一 evidence sha 的幂等记录")

    p = sub.add_parser("replay", help="从 fixtures 或证据 CSV 重放 revise 并与 golden 比对")
    p.add_argument("--fixtures", nargs="?", const="__DEFAULT__", default=None, help="fixtures 目录（默认 tests/fixtures）")
    p.add_argument("--evidence-csv", default=None)
    p.add_argument("--expected", default=None, help="CSV 重放时的 golden 期望文件")
    p.add_argument("--start-policy", default=None, help="CSV 重放时的起始 policy（默认 controller/policy-v1.json）")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("status", help="打印账本/最新 policy/round 状态")
    p.add_argument("--json", action="store_true")
    return ap


def _print_json(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    root = resolve_root(args.root)
    try:
        if args.cmd == "plan":
            res = plan_round(root, args.round, mode=args.mode, seeds=parse_seed_arg(args.seeds),
                             policy=args.policy, from_policy=args.from_policy, force=args.force, dry_run=args.dry_run)
            _print_json(res)
            return 0
        if args.cmd == "submit":
            res = submit_round(root, args.round, args.mode, dry_run=args.dry_run, gpu=args.gpu)
            _print_json(res)
            return 0
        if args.cmd == "collect":
            res = collect_round(root, args.round, dry_run=args.dry_run)
            _print_json(res)
            return 0
        if args.cmd == "review-check":
            res = review_check(root, args.round)
            _print_json(res)
            return 0 if res["ok"] else 4
        if args.cmd == "revise":
            res = revise_round(root, round_name=args.round, evidence_path=args.evidence, force=args.force)
            _print_json(res)
            if res["decision"] == "unresolved":
                return 2
            if res["decision"] == "needs_more_evidence":
                return 3
            return 0
        if args.cmd == "replay":
            if args.evidence_csv:
                res = replay_evidence_csv(resolve_input_path(root, args.evidence_csv), expected_path=args.expected,
                                          start_policy=args.start_policy)
                if args.json:
                    _print_json(res)
                else:
                    status_txt = "OK" if res["matched"] else "DIFF"
                    print(f"[{status_txt}] csv={Path(args.evidence_csv).name} round={res.get('round')} "
                          f"decision={res.get('decision')} rule={res.get('rule_id')} new_version={res.get('new_version')}")
                    print(f"  addresses_failure_keys={res.get('addresses_failure_keys')} "
                          f"hypothesis={res.get('hypothesis_id')} status={res.get('hypothesis_status')} "
                          f"claimed_success={res.get('claimed_success')}")
                    print(f"  diff_count={res.get('diff_count', len(res.get('diffs') or []))}")
                    for d in res.get("diffs") or []:
                        print(f"  DIFF {d['path']}: expected={d['expected']!r} actual={d['actual']!r}")
                return 0 if res["matched"] else 5
            fdir = root / "tests" / "fixtures" if (args.fixtures in (None, "__DEFAULT__")) else resolve_input_path(root, args.fixtures)
            res = replay_fixtures(fdir)
            if args.json:
                _print_json(res)
            else:
                for r in res["results"]:
                    tag = "OK" if r["matched"] else "DIFF"
                    print(f"[{tag}] case={r['case']} round={r.get('round')} decision={r.get('decision')} "
                          f"rule={r.get('rule_id')} new_version={r.get('new_version')} "
                          f"addresses_failure_keys={r.get('addresses_failure_keys')} "
                          f"hypothesis={r.get('hypothesis_id')} status={r.get('hypothesis_status')} "
                          f"claimed_success={r.get('claimed_success')}")
                    print(f"       diff_count={r.get('diff_count', 0)}")
                    for d in r.get("diffs") or []:
                        print(f"       DIFF {d['path']}: expected={d['expected']!r} actual={d['actual']!r}")
                print(f"replay fixtures: {res['matched']}/{res['total']} matched, ok={res['ok']}")
            return 0 if res["ok"] else 5
        if args.cmd == "status":
            rep = status_report(root)
            if args.json:
                _print_json(rep)
            else:
                _print_status(rep)
            return 0
    except ControllerError as e:
        print(f"错误: {e}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
