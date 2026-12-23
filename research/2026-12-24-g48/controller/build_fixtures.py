#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 tests/fixtures/ 下的固定证据与 golden 期望（可重放策略改写证据）。

用法：
  python3 controller/build_fixtures.py            # 重新生成 tests/fixtures/
  python3 controller/loop.py replay --fixtures    # 重放并与 golden 比对

内容：
  * c1-evidence.json        = evidence/round-c1.json 的逐字节副本（真实 c1 回收产物）；
  * policy-v2.json          = controller/policy-v2.json 的逐字节副本（PRS 起始策略）；
  * c1-expected.json + c1-policy-golden.json        CPFA→PRS（真实证据）；
  * prs-*-evidence.json / expected / policy-golden   PRS 仍失败 → 针对性待验证假设；
  * unknown-*-expected.json                          未知/缺证据 → needs_more_evidence（不换机制）；
  * unresolved-*-expected.json                       规则表无命中 → unresolved（交代理人工决定）；
  * confirm-*-expected.json + golden                 全部 PASS → confirm；
  * c1-evidence.csv + c1-csv-expected.json           CSV 形态重放。

除 c1 证据与 policy 副本外，其余为合成的小证据（仅用于验证决策引擎），不是实测成片结果。
"""
from __future__ import annotations

import copy
import csv
import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures"

spec = importlib.util.spec_from_file_location("g48_loop", ROOT / "controller" / "loop.py")
loop = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(loop)

REVIEW_FIELDS = loop.REVIEW_FIELDS
EVALUATOR = {
    "version": "g48-eval-1", "review_frames": 96, "orange_frames": [70, 95],
    "orange_threshold_px": 120, "orange_roi": {"x0": 0.30, "x1": 0.92, "y0": 0.18, "y1": 1.0},
    "review_fields": list(REVIEW_FIELDS),
}
ALL_PASS = {k: "pass" for k in REVIEW_FIELDS}
SEEDS = [9653171, 9653172, 9653173]


def _verdict(fields, orange):
    if any(fields.get(k) == "fail" for k in REVIEW_FIELDS) or orange[0]:
        return "FAIL"
    if all(fields.get(k) == "pass" for k in REVIEW_FIELDS):
        return "PASS"
    return "ABSTAIN"


def _reasons(fields, orange):
    out = []
    if orange[0]:
        out.append(f"orange_candidate_px={orange[1]}>=120")
    fails = [k for k in REVIEW_FIELDS if fields.get(k) == "fail"]
    if fails:
        out.append("review_fail:" + ",".join(fails))
    return out


def make_entry(round_name, name, seed, fields, orange=(False, 0, -1), reviewer_type="agent",
               confidence="high", provided=True, decoded=True, frames=96):
    """合成一个 seed 记录，字段形状与 collect_round 产出的 seed_results[i] 一致。"""
    fields = dict(fields)
    verdict = _verdict(fields, orange)
    video_path = f"media/{name}-96.mp4"
    vsha = loop.sha256_bytes(f"fixture-video:{name}".encode())
    rec = dict(fields)
    rec["confidence"] = confidence
    rec["reviewer"] = "synthetic fixture reviewer (%s, not a human)" % reviewer_type
    rec["reviewer_type"] = reviewer_type
    ev = {
        "evaluator": copy.deepcopy(EVALUATOR),
        "video": video_path,
        "sha256": vsha,
        "machine": {
            "decoded": bool(decoded), "decoded_frames": frames,
            "late_orange_max_px": orange[1], "late_orange_peak_frame": orange[2],
            "late_orange_candidate": bool(orange[0]),
        },
        "review": ({"provided": True, "reviewer": rec["reviewer"], "blinded_id": name,
                    "fields": fields, "confidence": confidence}
                   if provided else {"provided": False}),
        "verdict": verdict,
        "reasons": _reasons(fields, orange),
    }
    entry = {
        "seed": seed, "name": name,
        "video": {"path": video_path, "exists": True, "sha256": vsha, "bytes": 1000 + seed % 1000},
        "probe": {"width": 1344, "height": 624, "fps": "24/1", "container_frames": "96"},
        "review_file": {"path": f"review/{round_name}-review.json",
                        "sha256": loop.sha256_bytes(f"fixture-review:{round_name}".encode())},
        "review_record_sha256": loop.canonical_sha(rec),
        "reviewer_type": reviewer_type,
        "evaluate": ev,
        "review_validation_errors": loop.validate_review_record(rec) if provided else ["review_missing"],
    }
    loop.summarize_seed_entry(entry)
    return entry


def make_evidence(round_name, mode, entries, diagnostics):
    entries = copy.deepcopy(entries)
    for i, e in enumerate(entries):
        loop.summarize_seed_entry(e)
    facts = loop.derive_round_facts({"seed_results": entries})
    return {
        "schema": loop.SCHEMA_EVIDENCE,
        "round": round_name,
        "mode": mode,
        "seeds": [e["seed"] for e in entries],
        "names": [e["name"] for e in entries],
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
        "diagnostics": copy.deepcopy(diagnostics),
        "provenance": {
            "kind": "synthetic_fixture",
            "note": "合成的小证据，仅用于验证 revise 的规则路由/失败键匹配/门禁；不是实测成片结果，视频与评审哈希为占位摘要。",
        },
    }


def write_json(path: Path, obj) -> None:
    path.write_text(loop.dump_json(obj), encoding="utf-8")


def run_revise_in_sandbox(fixtures_dir: Path, evidence_name: str, start: dict):
    """在临时沙箱里按 replay 相同方式执行 revise，返回 (summary, new_policy)。"""
    with tempfile.TemporaryDirectory(prefix="g48-buildfix-") as td:
        sroot = Path(td)
        loop._sandbox_from_fixtures(sroot, fixtures_dir, start)
        evidence = json.loads((fixtures_dir / evidence_name).read_text(encoding="utf-8"))
        ev_dst = sroot / "evidence" / f"round-{evidence['round']}.json"
        ev_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(fixtures_dir / evidence_name, ev_dst)
        summary = loop.revise_round(sroot, round_name=evidence["round"])
        policy = None
        if summary.get("new_policy_file"):
            policy = json.loads((sroot / summary["new_policy_file"]).read_text(encoding="utf-8"))
        return summary, policy


def build_csv(real_evidence: dict, path: Path) -> None:
    cols = ["round", "mode", "seed", "name", "verdict", "confidence", "reviewer_type",
            "machine_decoded", "decoded_frames", "late_orange_max_px", "late_orange_peak_frame",
            "late_orange_candidate", "pulse_nonuniform", "adapter_holdout_weak", "encoder_holdout_weak",
            "encoder_holdout_fg_owner_acc"] + list(REVIEW_FIELDS)
    diag = real_evidence["diagnostics"]
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for e in real_evidence["seed_results"]:
            ev = e["evaluate"]
            m = ev["machine"]
            fields = ev["review"]["fields"]
            row = {
                "round": real_evidence["round"], "mode": real_evidence["mode"], "seed": e["seed"],
                "name": e["name"], "verdict": ev["verdict"], "confidence": ev["review"]["confidence"],
                "reviewer_type": e["reviewer_type"],
                "machine_decoded": "true" if m["decoded"] else "false",
                "decoded_frames": m["decoded_frames"],
                "late_orange_max_px": m["late_orange_max_px"],
                "late_orange_peak_frame": m["late_orange_peak_frame"],
                "late_orange_candidate": "true" if m["late_orange_candidate"] else "false",
                "pulse_nonuniform": "true" if diag["temporal_mapping"]["nonuniform"] else "false",
                "adapter_holdout_weak": "true" if diag["adapter"]["holdout_weak"] else "false",
                "encoder_holdout_weak": "true" if diag["encoder"]["holdout_weak"] else "false",
                "encoder_holdout_fg_owner_acc": diag["encoder"]["holdout_fg_owner_acc"],
            }
            for k in REVIEW_FIELDS:
                row[k] = fields[k]
            w.writerow(row)


EXPECT_KEYS = (
    "decision", "rule_id", "parent_version", "new_version", "new_policy_file", "mechanism_family",
    "mechanism_name", "next_mode", "hypothesis_id", "hypothesis_status", "claimed_success",
    "addresses_failure_keys", "unaddressed_failure_keys", "ablation_required_ids",
    "ablation_required_modes", "has_next_round_spec", "suggestion", "claimed_success",
    "failure_keys", "fixed_gates_sha256", "idempotent", "no_new_policy",
)


def pick(summary: dict) -> dict:
    out = {}
    for k in EXPECT_KEYS:
        if k in summary:
            out[k] = summary[k]
    return out


def main() -> int:
    FIX.mkdir(parents=True, exist_ok=True)
    real_evidence_path = ROOT / "evidence" / "round-c1.json"
    real_policy_v2 = ROOT / "controller" / "policy-v2.json"
    if not real_evidence_path.is_file() or not real_policy_v2.is_file():
        print("缺少 evidence/round-c1.json 或 controller/policy-v2.json；先跑 collect + revise", file=sys.stderr)
        return 1
    real_evidence = json.loads(real_evidence_path.read_text(encoding="utf-8"))
    diagnostics = real_evidence["diagnostics"]
    # 1) 真实产物副本
    shutil.copyfile(real_evidence_path, FIX / "c1-evidence.json")
    shutil.copyfile(real_policy_v2, FIX / "policy-v2.json")
    expected_policies = {}

    cases = []

    def add_case(cid, round_name, mode, entries, start, expected_fields, with_golden=False, note=""):
        ev = make_evidence(round_name, mode, entries, diagnostics)
        ev_name = f"{cid}-evidence.json"
        write_json(FIX / ev_name, ev)
        cases.append({"id": cid, "round": round_name, "evidence": ev_name, "expected": f"{cid}-expected.json",
                      "description": note, "start": start, "expected_fields": expected_fields,
                      "with_golden": with_golden})

    start_v1 = {"source": "controller/policy-v1.json", "target": "controller/policy-v1.json"}
    start_v2 = {"source": "controller/policy-v2.json", "target": "controller/policy-v2.json"}

    # 2) c1：真实证据（CPFA→PRS）
    cases.append({
        "id": "c1-cpfa-to-prs", "round": "c1", "evidence": "c1-evidence.json", "expected": "c1-expected.json",
        "description": "真实 c1 证据（三片 CPFA 四结构字段 fail + s3 late_orange_candidate + 实测脉冲时间映射非均匀）→ 规则 cpfa-nonuniform-timemap-to-prs → PRS 待验证假设",
        "start": start_v1,
        "expected_fields": {
            "decision": "switch_mechanism", "rule_id": "cpfa-nonuniform-timemap-to-prs", "parent_version": 1,
            "new_version": 2, "new_policy_file": "controller/policy-v2.json",
            "mechanism_family": "reverse_energy_gradient", "mechanism_name": "PRS", "next_mode": "prs",
            "hypothesis_id": "H-PRS-v2", "hypothesis_status": "pending_validation", "claimed_success": False,
            "addresses_failure_keys": ["single_vehicle_single_vault", "single_handwheel",
                                       "roll_direction_matches_geometry", "roof_contact_timing",
                                       "late_orange_candidate"],
            "unaddressed_failure_keys": [], "ablation_required_ids": ["zero", "shuffle"],
            "ablation_required_modes": ["prs-zero", "shuffle"], "has_next_round_spec": True,
            "suggestion": None, "fixed_gates_sha256": loop.canonical_sha(list(loop.FIXED_GATES)),
            "idempotent": False, "no_new_policy": False,
        },
        "with_golden": True,
    })

    # 3) PRS 仍失败：仅运动学字段 fail + encoder 留出弱 → 针对性假设
    def prs_entry(i, fields=None, orange=(False, 0, -1)):
        name = f"p2-s{i}"
        return make_entry("p2", name, SEEDS[i - 1], fields or ALL_PASS, orange=orange)

    e1 = prs_entry(1, {**ALL_PASS, "roll_direction_matches_geometry": "fail"})
    add_case("prs-kinematics-weak-encoder", "p2", "prs", [e1, prs_entry(2), prs_entry(3)], start_v2, {
        "decision": "targeted_hypothesis", "rule_id": "prs-kinematics-weak-encoder", "parent_version": 2,
        "new_version": 3, "new_policy_file": "controller/policy-v3.json",
        "mechanism_family": "reverse_energy_gradient", "mechanism_name": "PRS-geometry-gated", "next_mode": "prs",
        "hypothesis_id": "H-PRS-gated-geometry", "hypothesis_status": "pending_validation", "claimed_success": False,
        "addresses_failure_keys": ["roll_direction_matches_geometry"], "unaddressed_failure_keys": [],
        "ablation_required_ids": ["zero", "shuffle"], "ablation_required_modes": ["prs-zero", "shuffle"],
        "has_next_round_spec": False, "suggestion": None,
        "fixed_gates_sha256": loop.canonical_sha(list(loop.FIXED_GATES)), "idempotent": False, "no_new_policy": False,
    }, with_golden=True, note="PRS 下仅翻滚方向 fail 且 encoder 留出弱 → 针对性待验证假设（不声称成功，next_round_spec=null）")

    # 4) PRS 仍失败：仅身份字段 fail → 另一条针对性假设（证明按失败键分流）
    e1 = prs_entry(1, {**ALL_PASS, "single_handwheel": "fail"})
    add_case("prs-identity-reweight", "p2", "prs", [prs_entry(2), e1, prs_entry(3)], start_v2, {
        "decision": "targeted_hypothesis", "rule_id": "prs-identity-still-failing", "parent_version": 2,
        "new_version": 3, "mechanism_family": "reverse_energy_gradient", "mechanism_name": "PRS-identity-reweight",
        "next_mode": "prs", "hypothesis_id": "H-PRS-identity-reweight",
        "hypothesis_status": "pending_validation", "claimed_success": False,
        "addresses_failure_keys": ["single_handwheel"], "unaddressed_failure_keys": [],
        "ablation_required_ids": ["zero", "shuffle"], "ablation_required_modes": ["prs-zero", "shuffle"],
        "has_next_round_spec": False, "suggestion": None, "idempotent": False, "no_new_policy": False,
    }, with_golden=True, note="PRS 下仅单只手轮 fail → 身份重加权假设；与运动学失败分流")

    # 5) PRS 下四个结构字段全过、仅晚段橙光候选 → 仍整轮 FAIL，出橙光门控假设
    e3 = prs_entry(3, ALL_PASS, orange=(True, 271, 79))
    add_case("prs-orange-only", "p2", "prs", [prs_entry(1), prs_entry(2), e3], start_v2, {
        "decision": "targeted_hypothesis", "rule_id": "prs-orange-remains", "parent_version": 2,
        "new_version": 3, "mechanism_family": "reverse_energy_gradient", "mechanism_name": "PRS-late-orange-gate",
        "next_mode": "prs", "hypothesis_id": "H-PRS-late-orange-gate",
        "hypothesis_status": "pending_validation", "claimed_success": False,
        "addresses_failure_keys": ["late_orange_candidate"], "unaddressed_failure_keys": [],
        "ablation_required_ids": ["zero", "shuffle"], "ablation_required_modes": ["prs-zero", "shuffle"],
        "has_next_round_spec": False, "suggestion": None, "idempotent": False, "no_new_policy": False,
    }, with_golden=True, note="PRS 结构全过但 s3 晚段橙光候选 → 仍 FAIL；出晚段门控待验证假设")

    # 6) 未知/缺评审 → needs_more_evidence，不换机制
    u1 = make_entry("c1u", "c1u-s1", SEEDS[0], ALL_PASS)
    u2 = make_entry("c1u", "c1u-s2", SEEDS[1], ALL_PASS)
    u3 = make_entry("c1u", "c1u-s3", SEEDS[2], {**ALL_PASS, "single_handwheel": "unknown"}, confidence="medium")
    add_case("unknown-no-switch", "c1u", "cpfa", [u1, u2, u3], start_v1, {
        "decision": "needs_more_evidence", "rule_id": None, "parent_version": 1, "new_version": None,
        "new_policy_file": None, "mechanism_family": "forward_velocity_adapter", "mechanism_name": "CPFA",
        "next_mode": "cpfa", "hypothesis_id": "H-CPFA-forward-v1", "hypothesis_status": "unchanged",
        "claimed_success": False, "addresses_failure_keys": [], "unaddressed_failure_keys": [],
        "ablation_required_ids": [], "ablation_required_modes": [], "has_next_round_spec": False,
        "suggestion": "collect_missing_review_or_fix_video_then_rerun_collect",
        "fixed_gates_sha256": loop.canonical_sha(list(loop.FIXED_GATES)), "idempotent": False, "no_new_policy": True,
    }, note="s3 的 single_handwheel 为 unknown → 整轮 ABSTAIN/NEEDS_AGENT_REVIEW，不触发 CPFA→PRS 切换")

    # 7) 规则表无命中 → unresolved
    m1 = prs_entry(1, {**ALL_PASS, "single_handwheel": "fail"})
    m3 = prs_entry(3, ALL_PASS, orange=(True, 271, 79))
    add_case("unresolved-prs-mixed", "p2m", "prs", [m1, prs_entry(2), m3], start_v2, {
        "decision": "unresolved", "rule_id": None, "parent_version": 2, "new_version": None,
        "new_policy_file": None, "mechanism_family": "reverse_energy_gradient", "mechanism_name": "PRS",
        "next_mode": "prs", "hypothesis_id": "H-PRS-v2", "hypothesis_status": "unchanged",
        "claimed_success": False, "addresses_failure_keys": [], "unaddressed_failure_keys": [],
        "ablation_required_ids": [], "ablation_required_modes": [], "has_next_round_spec": False,
        "suggestion": "agent_manual_decision_required",
        "fixed_gates_sha256": loop.canonical_sha(list(loop.FIXED_GATES)), "idempotent": False, "no_new_policy": True,
    }, note="身份字段 fail + 晚段橙光候选同时出现，当前 PRS 规则表无命中 → unresolved，交代理人工决定")

    # 8) 全部 PASS → confirm
    c1 = make_entry("p2c", "p2c-s1", SEEDS[0], ALL_PASS)
    c2 = make_entry("p2c", "p2c-s2", SEEDS[1], ALL_PASS)
    c3 = make_entry("p2c", "p2c-s3", SEEDS[2], ALL_PASS)
    add_case("confirm-all-pass", "p2c", "prs", [c1, c2, c3], start_v2, {
        "decision": "confirm", "rule_id": "confirm-pass", "parent_version": 2, "new_version": 3,
        "new_policy_file": "controller/policy-v3.json", "mechanism_family": "reverse_energy_gradient",
        "mechanism_name": "PRS", "next_mode": "prs", "hypothesis_id": "H-PRS-v2",
        "hypothesis_status": "confirmed_on_round", "claimed_success": True,
        "addresses_failure_keys": [], "unaddressed_failure_keys": [],
        "ablation_required_ids": ["zero", "shuffle"], "ablation_required_modes": ["prs-zero", "shuffle"],
        "has_next_round_spec": False, "suggestion": None,
        "fixed_gates_sha256": loop.canonical_sha(list(loop.FIXED_GATES)), "idempotent": False, "no_new_policy": False,
    }, with_golden=True, note="三片全部 PASS（经重算）才 confirm；任一 seed 退步都不会走到这里")

    # 写出 evidence + expected + golden
    manifest_cases = []
    for c in cases:
        cid = c["id"]
        start = c["start"]
        summary, policy = run_revise_in_sandbox(FIX, c["evidence"], start)
        expected = {"case": cid, "description": c["description"], "start_policy": start, "expected": {}}
        for k, v in c["expected_fields"].items():
            actual = summary.get(k)
            assert loop.scalar_eq(actual, v) or actual == v, f"{cid}: builder 自检失败 {k}: expected={v!r} actual={actual!r}"
            expected["expected"][k] = v
        # 额外强校验：evidence_sha256 绑定到 fixture 字节；addresses/unaddressed 一致
        expected["expected"]["evidence_sha256"] = loop.sha256_file(FIX / c["evidence"])
        assert summary.get("evidence_sha256") == expected["expected"]["evidence_sha256"], cid
        if c["with_golden"]:
            assert policy is not None, cid
            golden_name = f"{cid}-policy-golden.json"
            write_json(FIX / golden_name, policy)
            expected["golden_policy_file"] = golden_name
            expected["full_policy_equality"] = True
            expected_policies[cid] = summary.get("new_policy_sha256")
        else:
            assert policy is None and summary.get("new_policy_file") is None, cid
        write_json(FIX / c["expected"], expected)
        manifest_cases.append({"id": cid, "round": c["round"], "evidence": c["evidence"],
                               "expected": c["expected"], "description": c["description"]})

    # c1 golden 必须与真实 controller/policy-v2.json 字节一致
    assert expected_policies.get("c1-cpfa-to-prs") == loop.sha256_file(real_policy_v2), \
        "c1 golden 与真实 policy-v2.json 不一致"

    # CSV 形态
    csv_path = FIX / "c1-evidence.csv"
    build_csv(real_evidence, csv_path)
    with tempfile.TemporaryDirectory(prefix="g48-csvfix-") as td:
        sroot = Path(td)
        (sroot / "controller").mkdir(parents=True, exist_ok=True)
        (sroot / "evidence").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / "controller" / "policy-v1.json", sroot / "controller" / "policy-v1.json")
        csv_ev = loop.evidence_from_csv(csv_path)
        loop.write_json(sroot / "evidence" / f"round-{csv_ev['round']}.json", csv_ev)
        csv_summary = loop.revise_round(sroot, round_name=csv_ev["round"])
    csv_expected_fields = {
        "decision": "switch_mechanism", "rule_id": "cpfa-nonuniform-timemap-to-prs", "parent_version": 1,
        "new_version": 2, "mechanism_family": "reverse_energy_gradient", "mechanism_name": "PRS", "next_mode": "prs",
        "hypothesis_id": "H-PRS-v2", "hypothesis_status": "pending_validation", "claimed_success": False,
        "addresses_failure_keys": ["single_vehicle_single_vault", "single_handwheel",
                                   "roll_direction_matches_geometry", "roof_contact_timing",
                                   "late_orange_candidate"],
        "unaddressed_failure_keys": [], "ablation_required_ids": ["zero", "shuffle"],
        "ablation_required_modes": ["prs-zero", "shuffle"], "has_next_round_spec": True,
        "failure_keys": ["single_vehicle_single_vault", "single_handwheel",
                         "roll_direction_matches_geometry", "roof_contact_timing", "late_orange_candidate"],
        "fixed_gates_sha256": loop.canonical_sha(list(loop.FIXED_GATES)),
    }
    for k, v in csv_expected_fields.items():
        assert csv_summary.get(k) == v, f"c1 CSV 自检失败 {k}: expected={v!r} actual={csv_summary.get(k)!r}"
    write_json(FIX / "c1-csv-expected.json", {"case": "c1-evidence-csv", "expected": csv_expected_fields})

    manifest = {
        "schema": "g48-replay-fixtures/1",
        "note": "固定证据 JSON + golden 期望；由 controller/build_fixtures.py 生成。c1 为真实回收证据，其余为合成小证据（不是实测成片）。",
        "cases": manifest_cases,
        "csv_cases": [{"id": "c1-evidence-csv", "csv": "c1-evidence.csv", "expected": "c1-csv-expected.json",
                       "start_policy": "controller/policy-v1.json"}],
    }
    write_json(FIX / "manifest.json", manifest)
    print(f"fixtures written: {len(manifest_cases)} json cases + 1 csv case -> {FIX}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
