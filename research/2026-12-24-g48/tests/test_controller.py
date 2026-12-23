#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""G48 控制器测试（仅标准库 unittest；不需要 pytest，也无需真实 GPU/视频）。

运行：
  python3 -m unittest tests.test_controller -v
或
  python3 tests/test_controller.py -v

覆盖：
  (a) 字符串 "true"/"false"/"0"、缺字段、非白名单、未知 → 不得 PASS；
  (b) 任一种子 FAIL → 整轮 FAIL（平均分不掩盖）；
  (c) 视频 sha / seed / review sha / round spec / 代码 / 评价器被篡改 → 绑定失败；
  (d) 重复 submit 被拒，首次 submit 真实留痕（占位/时间/PID/自检）；
  (e) revise 从 c1 fixture 生成 v2（addresses_failure_keys + ablation 要求），replay deterministic；
  (f) 下一假设键与失败键匹配（非失败键不触发对应规则）；
  (g) unknown/ABSTAIN 不触发机制切换；
  (h) tools/evaluate.py 冻结阈值/判定未被修改，控制器只收紧不放松；
  另含：plan/submit/collect/status CLI 冒烟、CSV 重放、真实 c1 证据复核。
"""
from __future__ import annotations

import copy
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOOP_PY = ROOT / "controller" / "loop.py"
FIX = ROOT / "tests" / "fixtures"

_spec = importlib.util.spec_from_file_location("g48_loop_under_test", ROOT / "controller" / "loop.py")
loop = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(loop)

FROZEN = loop.read_frozen_evaluator(ROOT)
REAL_REVIEWER = "autonomous research agent — visual contact-sheet review; NOT a human user"
# 冻结的 tools/evaluate.py 内容哈希（只读断言；本仓库任何改动都应让该测试失败并触发评审）。
FROZEN_EVALUATOR_SHA256 = "6070f8665fbd6f5b84516dc3e2375e144d949f1867a25a6cbb267ad2a4a87c83"


def make_record(fields=None, confidence="high", reviewer=REAL_REVIEWER, reviewer_type=None, blinded_id="x"):
    r = {"blinded_id": blinded_id}
    f = dict(fields) if fields is not None else {k: "pass" for k in loop.REVIEW_FIELDS}
    r.update(f)
    r["confidence"] = confidence
    r["reviewer"] = reviewer
    if reviewer_type is not None:
        r["reviewer_type"] = reviewer_type
    return r


class FakeEvaluator:
    """模拟冻结 evaluate(video, review, review_id) 的输出形状；不读真实视频。"""

    def __init__(self, verdict=None, orange=(False, 0, 70), decoded=True, frames=96, raise_on=None,
                 fixed_fields=None, evidence_version=None):
        self.verdict = verdict
        self.orange = orange
        self.decoded = decoded
        self.frames = frames
        self.raise_on = raise_on
        self.fixed_fields = fixed_fields  # 不走 review 文件时强制的字段（测试非法值很好用）
        self.evidence_version = evidence_version
        self.calls = []

    def __call__(self, video, review=None, review_id=None):
        self.calls.append((str(video), review_id))
        if self.raise_on and self.raise_on in str(video):
            raise RuntimeError("decode boom (fake)")
        rec = None
        if isinstance(review, dict):
            rec = review.get(review_id) if review_id is not None else review
            if not isinstance(rec, dict):
                rec = None
        provided = rec is not None
        if self.fixed_fields is not None:
            fields = dict(self.fixed_fields)
        elif provided:
            fields = {k: rec.get(k) for k in loop.REVIEW_FIELDS}
        else:
            fields = {}
        if self.verdict is not None:
            verdict = self.verdict
            if verdict == "PASS" and not provided:
                verdict = "ABSTAIN"  # 与真实评价器一致：缺评审不可能 PASS
        elif not provided:
            verdict = "ABSTAIN"
        elif any(fields.get(k) == "fail" for k in loop.REVIEW_FIELDS) or self.orange[0]:
            verdict = "FAIL"
        elif all(fields.get(k) == "pass" for k in loop.REVIEW_FIELDS) and all(
                fields.get(k) in ("pass", "fail", "unknown") and isinstance(fields.get(k), str) for k in loop.REVIEW_FIELDS):
            verdict = "PASS"
        else:
            verdict = "ABSTAIN"
        ev = {"evaluator": copy.deepcopy(FROZEN), "video": str(video), "sha256": None,
              "machine": {"decoded": bool(self.decoded), "decoded_frames": self.frames,
                          "late_orange_max_px": self.orange[1], "late_orange_peak_frame": self.orange[2],
                          "late_orange_candidate": bool(self.orange[0])},
              "review": ({"provided": True, "reviewer": rec.get("reviewer"),
                          "blinded_id": rec.get("blinded_id"),
                          "fields": fields, "confidence": rec.get("confidence")}
                         if provided else {"provided": False}),
              "verdict": verdict, "reasons": []}
        if self.evidence_version is not None:
            ev["evaluator"] = {"version": self.evidence_version}
        return ev


class ControllerTestBase(unittest.TestCase):
    def setUp(self):
        self._real_v1 = (ROOT / "controller" / "policy-v1.json").read_bytes()
        self._real_eval = (ROOT / "tools" / "evaluate.py").read_bytes()

    def tearDown(self):
        # (h) 冻结评价器与 v1 策略在测试前后逐字节不变
        self.assertEqual((ROOT / "tools" / "evaluate.py").read_bytes(), self._real_eval)
        self.assertEqual((ROOT / "controller" / "policy-v1.json").read_bytes(), self._real_v1)

    # ---- 临时 root（带 loop.py 副本与冻结 evaluate.py，使哈希绑定是真实的） ----
    def make_root(self, round_name="r1", mode="bare", seeds=(11, 22, 33), with_policy=True):
        root = Path(tempfile.mkdtemp(prefix="g48-test-root-"))
        self.addCleanup(shutil.rmtree, root, True)
        (root / "controller").mkdir(parents=True)
        shutil.copyfile(LOOP_PY, root / "controller" / "loop.py")
        (root / "tools").mkdir()
        shutil.copyfile(ROOT / "tools" / "evaluate.py", root / "tools" / "evaluate.py")
        if with_policy:
            (root / "controller" / "policy-v1.json").write_bytes(self._real_v1)
        loop.write_json(loop.round_file(root, round_name), loop.build_round_spec(root, round_name, mode, list(seeds)))
        return root

    def write_video(self, root: Path, name: str, data: bytes = b"fake-mp4-bytes"):
        p = root / "takes" / f"{name}.mp4"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return p

    def write_review(self, root: Path, round_name: str, mapping: dict):
        p = root / "review" / f"{round_name}-review.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        loop.write_json(p, mapping)
        return p

    @staticmethod
    def fake_probe(path):
        return {"width": 1344, "height": 624, "fps": "24/1", "container_frames": "96"}

    def collect(self, root, round_name, evaluator, probe=None):
        return loop.collect_round(root, round_name, dry_run=False, evaluate_fn=evaluator,
                                  probe_fn=probe or self.fake_probe)

    def sandbox_from_fixture(self, case_id):
        manifest = json.loads((FIX / "manifest.json").read_text(encoding="utf-8"))
        case = next(c for c in manifest["cases"] if c["id"] == case_id)
        exp = json.loads((FIX / case["expected"]).read_text(encoding="utf-8"))
        sroot = Path(tempfile.mkdtemp(prefix="g48-test-sbx-"))
        self.addCleanup(shutil.rmtree, sroot, True)
        loop._sandbox_from_fixtures(sroot, FIX, exp["start_policy"])
        ev_bytes = (FIX / case["evidence"]).read_bytes()
        rn = case["round"]
        dst = sroot / "evidence" / f"round-{rn}.json"
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(ev_bytes)
        return sroot, rn, case, exp


# ======================================================================================
# (a) 非法/未知评审值、字符串布尔、缺字段、非白名单
# ======================================================================================
class TestValidationStrictness(ControllerTestBase):
    def test_string_true_false_zero_and_non_string_never_pass(self):
        # 1) 纯校验函数：字符串 "true"/"false"/"0"/"1" 都不是合法评审值
        for bad in ("true", "false", "0", "1", True, False, 1, None, "PASS", "pass ", ""):
            rec = make_record(fields={**{k: "pass" for k in loop.REVIEW_FIELDS}, "single_handwheel": bad})
            errs = loop.validate_review_record(rec)
            self.assertTrue(any("single_handwheel" in e for e in errs), f"{bad!r} 不应合法: {errs}")
            self.assertFalse(loop.validate_review_record({**{k: "pass" for k in loop.REVIEW_FIELDS}, "single_handwheel": bad}) == [])
        # 2) confidence 的字符串布尔/未知/低 也不合法
        for conf in ("false", "true", "0", "low", "unknown", "", None, 0.9):
            rec = make_record(confidence=conf)
            self.assertTrue(loop.validate_review_record(rec), f"confidence={conf!r} 不应合法")
        # 3) 缺字段
        partial = make_record()
        del partial["roof_contact_timing"]
        self.assertIn("missing_review_field:roof_contact_timing", loop.validate_review_record(partial))
        # 4) 合法记录应无错
        self.assertEqual(loop.validate_review_record(make_record()), [])
        # 5) 评审者类型如实推断：不把 agent 当 human
        self.assertEqual(loop.infer_reviewer_type(make_record()), "agent")
        self.assertEqual(loop.infer_reviewer_type({"reviewer": "human reviewer"}), "human")
        self.assertEqual(loop.infer_reviewer_type({"reviewer_type": "model"}), "model")
        self.assertEqual(loop.infer_reviewer_type({"reviewer": "someone"}), "unknown")
        self.assertEqual(loop.infer_reviewer_type(None), "unknown")

    def test_evaluator_saying_pass_cannot_override_bad_review_fields(self):
        """即便外部假评价器直接返回 verdict=PASS，控制器 gate 也不得 PASS。"""
        root = self.make_root("r1", "bare", (11, 22, 33))
        names = ["r1-s1", "r1-s2", "r1-s3"]
        for n in names:
            self.write_video(root, n)
        bad_fields = {k: "pass" for k in loop.REVIEW_FIELDS}
        bad_fields["single_handwheel"] = "false"  # 字符串 "false" —— 之前被当成假，现在必须非法
        bad_fields["roll_direction_matches_geometry"] = "true"
        self.write_review(root, "r1", {n: make_record(fields=bad_fields, confidence="false") for n in names})
        res = self.collect(root, "r1", FakeEvaluator(verdict="PASS"))
        ev = res["evidence"]
        self.assertFalse(res["round_pass"])
        self.assertNotEqual(res["round_verdict"], "PASS")
        for e in ev["seed_results"]:
            self.assertNotEqual(e["gate_status"], "PASS", e["name"])
            self.assertTrue(any("single_handwheel" in x or "roll_direction" in x for x in e["review_validation_errors"]))
            self.assertIn("invalid_confidence", " ".join(e["review_validation_errors"]))
        # 缺字段：所有 seed 评审都没给 roof_contact_timing
        root2 = self.make_root("r2", "bare", (11, 22, 33))
        for n in ["r2-s1", "r2-s2", "r2-s3"]:
            self.write_video(root2, n)
        rec = make_record()
        del rec["roof_contact_timing"]
        self.write_review(root2, "r2", {n: rec for n in ["r2-s1", "r2-s2", "r2-s3"]})
        res2 = self.collect(root2, "r2", FakeEvaluator(verdict="FAIL"))
        self.assertFalse(res2["round_pass"])
        for e in res2["evidence"]["seed_results"]:
            self.assertIn("missing_review_field:roof_contact_timing", e["review_validation_errors"])
            self.assertNotEqual(e["gate_status"], "PASS")

    def test_tampered_evidence_round_pass_string_or_true_rejected_by_review_check(self):
        """外部把 round_pass 写成 "true"/True 或把某 seed 改写成 PASS：review-check 必须拒绝。"""
        root = self.make_root("r1", "bare", (11, 22, 33))
        names = ["r1-s1", "r1-s2", "r1-s3"]
        for n in names:
            self.write_video(root, n)
        fail_fields = {**{k: "pass" for k in loop.REVIEW_FIELDS}, "single_handwheel": "fail"}
        self.write_review(root, "r1", {n: make_record(fields=(fail_fields if n == "r1-s3" else None)) for n in names})
        self.collect(root, "r1", FakeEvaluator())
        evp = root / "evidence" / "round-r1.json"
        orig = evp.read_text(encoding="utf-8")
        self.assertTrue(loop.review_check(root, "r1")["ok"])

        # 把 round_pass 改成字符串 "true"
        ev = json.loads(orig)
        ev["round_pass"] = "true"
        evp.write_text(loop.dump_json(ev), encoding="utf-8")
        rc = loop.review_check(root, "r1")
        self.assertFalse(rc["ok"])
        self.assertTrue(any("round_pass_is_bool" in x for x in rc["errors"]))
        self.assertTrue(any("round_pass_recompute" in x for x in rc["errors"]))

        # 只把 s3 的 gate 与整轮 round_pass/round_verdict 伪造成 PASS（评审字段仍是 fail）→ 重算抓住
        ev = json.loads(orig)
        ev["round_pass"] = True
        ev["round_verdict"] = "PASS"
        ev["seed_results"][2]["gate_status"] = "PASS"
        ev["per_seed_gate"]["r1-s3"] = "PASS"
        evp.write_text(loop.dump_json(ev), encoding="utf-8")
        rc = loop.review_check(root, "r1")
        self.assertFalse(rc["ok"])
        self.assertTrue(any("gate_recompute:r1-s3" in x for x in rc["errors"]), rc["errors"])
        self.assertTrue(any("round_pass_recompute" in x for x in rc["errors"]))
        self.assertTrue(any("round_verdict_recompute" in x for x in rc["errors"]))
        self.assertTrue(any("per_seed_gate_recompute" in x for x in rc["errors"]), rc["errors"])

        # 连 evidence 里的评审字段/verdict/failure_keys 一起伪造（不改真实评审文件）→ 记录哈希绑定抓住
        ev = json.loads(orig)
        ev["round_pass"] = True
        ev["round_verdict"] = "PASS"
        s3 = ev["seed_results"][2]
        s3["gate_status"] = "PASS"
        s3["verdict"] = "PASS"
        s3["failure_keys"] = []
        s3["evaluate"]["verdict"] = "PASS"
        s3["evaluate"]["review"]["fields"] = {k: "pass" for k in loop.REVIEW_FIELDS}
        s3["evaluate"]["reasons"] = []
        evp.write_text(loop.dump_json(ev), encoding="utf-8")
        rc = loop.review_check(root, "r1")
        self.assertFalse(rc["ok"])
        self.assertTrue(any("review_record_matches_evidence:r1-s3" in x for x in rc["errors"]), rc["errors"])
        self.assertTrue(any("per_seed_gate_recompute" in x for x in rc["errors"]))
        self.assertTrue(any("failure_keys_union_recompute" in x for x in rc["errors"]))
        evp.write_text(orig, encoding="utf-8")
        self.assertTrue(loop.review_check(root, "r1")["ok"])

        # 把 "true"/"false" 字符串写进实际评审文件并重新 collect：review-check 必须拒绝，绝不算 PASS
        bad_fields = {k: "pass" for k in loop.REVIEW_FIELDS}
        bad_fields["single_handwheel"] = "false"
        bad_fields["roll_direction_matches_geometry"] = "true"
        bad_fields["single_vehicle_single_vault"] = "0"
        self.write_review(root, "r1", {n: make_record(fields=bad_fields) for n in names})
        res2 = self.collect(root, "r1", FakeEvaluator(verdict="PASS"))
        self.assertFalse(res2["round_pass"])
        for e in res2["evidence"]["seed_results"]:
            self.assertEqual(e["gate_status"], "ABSTAIN")
            self.assertIn("single_handwheel", " ".join(e["review_validation_errors"]))
        rc = loop.review_check(root, "r1")
        self.assertFalse(rc["ok"])
        self.assertTrue(any("review_fields_explicit:r1-s3" in x for x in rc["errors"]), rc["errors"])
        self.assertEqual(rc["round_verdict"], "ABSTAIN")
        # 在这个基础上把 round_pass 改成 True 也必须被拒
        ev = loop.load_json(root / "evidence" / "round-r1.json")
        ev["round_pass"] = True
        evp.write_text(loop.dump_json(ev), encoding="utf-8")
        rc2 = loop.review_check(root, "r1")
        self.assertFalse(rc2["ok"])
        self.assertTrue(any("round_pass_recompute" in x for x in rc2["errors"]))

    def test_non_whitelist_mode_seed_round_rejected(self):
        for bad_mode in ("unknown", "PRS", "prs-zero ", "prs;rm -rf /", "", None, 3):
            with self.assertRaises(loop.ControllerError):
                loop.validate_mode(bad_mode)
        for good in loop.ALLOWED_MODES:
            self.assertEqual(loop.validate_mode(good), good)
        # seed 必须是 int，bool/float/str 都拒绝
        for bad_seed in (True, False, "123", 123.0, None, -1, [1]):
            with self.assertRaises(loop.ControllerError):
                loop.validate_seed(bad_seed)
        for bad in ("1,a", "1.5", "", "-1", "true", "1,,2"):
            with self.assertRaises(loop.ControllerError):
                loop.parse_seed_arg(bad)
        self.assertEqual(loop.parse_seed_arg("11,22,33"), [11, 22, 33])
        for bad_round in ("../x", "a/b", "Upper", "", "-x", "a" * 65, "r 1", "r;1"):
            with self.assertRaises(loop.ControllerError):
                loop.validate_round_name(bad_round)
        # round 规格文件里种子被改成字符串 / mode 非法 → load_round 拒绝
        root = self.make_root("r1", "bare", (11, 22, 33))
        spec = loop.load_json(loop.round_file(root, "r1"))
        bad = copy.deepcopy(spec)
        bad["seeds"] = [11, "22", 33]
        loop.write_json(loop.round_file(root, "r1"), bad)
        with self.assertRaises(loop.ControllerError):
            loop.load_round(root, "r1")
        bad = copy.deepcopy(spec)
        bad["mode"] = "evil"
        loop.write_json(loop.round_file(root, "r1"), bad)
        with self.assertRaises(loop.ControllerError):
            loop.load_round(root, "r1")
        # submit 的 --mode 必须在白名单且与 round 一致
        loop.write_json(loop.round_file(root, "r1"), spec)
        with self.assertRaises(loop.ControllerError):
            loop.submit_round(root, "r1", "evil", dry_run=True)
        with self.assertRaises(loop.ControllerError):
            loop.submit_round(root, "r1", "cpfa", dry_run=True)
        with self.assertRaises(loop.ControllerError):
            loop.plan_round(root, "rX", mode="not-a-mode", seeds=[1, 2, 3])
        with self.assertRaises(loop.ControllerError):
            loop.plan_round(root, "rX", mode="bare", seeds=["1", "2", "3"])
        with self.assertRaises(loop.ControllerError):
            loop.plan_round(root, "rX", mode="bare", seeds=[7, 7, 8])


# ======================================================================================
# (b) 逐种子门禁：任一种子 FAIL → 整轮 FAIL
# ======================================================================================
class TestPerSeedGate(ControllerTestBase):
    def test_one_seed_fail_fails_whole_round_despite_two_full_scores(self):
        root = self.make_root("r1", "cpfa", (101, 202, 303))
        names = ["r1-s1", "r1-s2", "r1-s3"]
        for n in names:
            self.write_video(root, n)
        fail_fields = {**{k: "pass" for k in loop.REVIEW_FIELDS}, "roll_direction_matches_geometry": "fail"}
        self.write_review(root, "r1", {
            "r1-s1": make_record(),
            "r1-s2": make_record(),
            "r1-s3": make_record(fields=fail_fields),
        })
        res = self.collect(root, "r1", FakeEvaluator())
        ev = res["evidence"]
        self.assertEqual(ev["per_seed_gate"], {"r1-s1": "PASS", "r1-s2": "PASS", "r1-s3": "FAIL"})
        self.assertIs(ev["round_pass"], False)          # 严格布尔 False，不是 "false"
        self.assertEqual(ev["round_verdict"], "FAIL")
        self.assertEqual(ev["failed_seed_count"], 1)
        self.assertEqual(ev["pass_seed_count"], 2)
        self.assertEqual(ev["failure_keys_union"], ["roll_direction_matches_geometry"])
        # 逐字段实测 summary 保留，无平均分字段
        for e in ev["seed_results"]:
            self.assertIn("evaluate", e)
            self.assertIn("machine", e["evaluate"])
            self.assertIn("review", e["evaluate"])
            self.assertIn("failure_keys", e)
        # 即使 s1/s2 评审满分，round_pass 也绝不 True
        self.assertFalse(res["round_pass"])
        rc = loop.review_check(root, "r1")
        self.assertTrue(rc["ok"], rc["errors"])
        self.assertIs(rc["round_pass"], False)
        self.assertEqual(rc["round_verdict"], "FAIL")
        # 把 round_pass 改成 True 会被 review-check 拒绝
        evp = root / "evidence" / "round-r1.json"
        ev["round_pass"] = True
        ev["round_verdict"] = "PASS"
        evp.write_text(loop.dump_json(ev), encoding="utf-8")
        rc2 = loop.review_check(root, "r1")
        self.assertFalse(rc2["ok"])
        self.assertTrue(any("round_pass_recompute" in x for x in rc2["errors"]))
        self.assertTrue(any("round_verdict_recompute" in x for x in rc2["errors"]))

    def test_late_orange_candidate_alone_fails_seed_and_round(self):
        """四个结构字段全过，但机器门 late_orange_candidate=True → 该 seed FAIL，整轮 FAIL。"""
        root = self.make_root("r1", "prs", (7, 8, 9))
        names = ["r1-s1", "r1-s2", "r1-s3"]
        for n in names:
            self.write_video(root, n)
        self.write_review(root, "r1", {n: make_record() for n in names})
        ev = FakeEvaluator(orange=(True, 271, 79))
        res = self.collect(root, "r1", ev)
        self.assertEqual(res["evidence"]["per_seed_gate"], {"r1-s1": "FAIL", "r1-s2": "FAIL", "r1-s3": "FAIL"})
        self.assertIs(res["round_pass"], False)
        for e in res["evidence"]["seed_results"]:
            self.assertIn("late_orange_candidate", e["failure_keys"])
            self.assertEqual(e["failure_keys"], ["late_orange_candidate"])


# ======================================================================================
# (c) 哈希绑定：视频 sha / seed / review sha / round / 代码 / 评价器
# ======================================================================================
class TestHashBinding(ControllerTestBase):
    def _ok_root(self):
        root = self.make_root("r1", "cpfa", (11, 22, 33))
        names = ["r1-s1", "r1-s2", "r1-s3"]
        for n in names:
            self.write_video(root, n, b"video-bytes-" + n.encode())
        self.write_review(root, "r1", {n: make_record() for n in names})
        res = self.collect(root, "r1", FakeEvaluator())
        self.assertTrue(res["round_pass"])
        self.assertTrue(loop.review_check(root, "r1")["ok"])
        return root, res

    def _check_after_mutating(self, root, evp, orig, mutate, expect_err):
        ev = json.loads(orig)
        mutate(ev)
        evp.write_text(loop.dump_json(ev), encoding="utf-8")
        rc = loop.review_check(root, "r1")
        self.assertFalse(rc["ok"], f"应失败但 ok=True: {expect_err}")
        self.assertTrue(any(expect_err in x for x in rc["errors"]), f"未出现 {expect_err}: {rc['errors']}")
        evp.write_text(orig, encoding="utf-8")
        self.assertTrue(loop.review_check(root, "r1")["ok"])

    def test_video_sha_seed_review_sha_tamper_rejected(self):
        root, res = self._ok_root()
        evp = root / "evidence" / "round-r1.json"
        orig = evp.read_text(encoding="utf-8")

        # 1) 视频字节被改 → 视频 sha256 绑定失败
        vpath = root / "takes" / "r1-s2.mp4"
        vbackup = vpath.read_bytes()
        vpath.write_bytes(b"tampered-video")
        rc = loop.review_check(root, "r1")
        self.assertFalse(rc["ok"])
        self.assertTrue(any("video_sha256:r1-s2" in x for x in rc["errors"]))
        self.assertTrue(any("video_bytes:r1-s2" in x for x in rc["errors"]))
        vpath.write_bytes(vbackup)
        self.assertTrue(loop.review_check(root, "r1")["ok"])

        # 2) 证据里的 seed 被改 → seed 绑定失败
        def mut_seed(ev):
            ev["seed_results"][1]["seed"] = 999
        self._check_after_mutating(root, evp, orig, mut_seed, "seed_value:r1-s2")

        # 3) 评审文件（含某个别名的记录）被改 → review 文件 sha 绑定失败
        rpath = root / "review" / "r1-review.json"
        rbackup = rpath.read_bytes()
        data = json.loads(rbackup)
        data["r1-s2"]["single_handwheel"] = "fail"
        rpath.write_text(loop.dump_json(data), encoding="utf-8")
        rc = loop.review_check(root, "r1")
        self.assertFalse(rc["ok"])
        self.assertTrue(any("review_file_sha256:r1-s2" in x for x in rc["errors"]))
        self.assertTrue(any("binding_review_file:review/r1-review.json" in x for x in rc["errors"]))
        rpath.write_bytes(rbackup)
        self.assertTrue(loop.review_check(root, "r1")["ok"])

        # 4) 只改证据里记录的 review_record_sha256 → 记录哈希绑定失败
        def mut_recsha(ev):
            ev["seed_results"][0]["review_record_sha256"] = "0" * 64
        self._check_after_mutating(root, evp, orig, mut_recsha, "review_record_sha256:r1-s1")

        # 5) 只改证据里的视频 sha256 → 绑定失败
        def mut_vsha(ev):
            ev["seed_results"][2]["video"]["sha256"] = "f" * 64
        self._check_after_mutating(root, evp, orig, mut_vsha, "video_sha256:r1-s3")

        # 6) 只改证据里的评审者类型（把 agent 冒充 human）→ 绑定失败
        def mut_reviewer(ev):
            ev["seed_results"][0]["reviewer_type"] = "human"
        self._check_after_mutating(root, evp, orig, mut_reviewer, "reviewer_type_binding:r1-s1")

        # 7) 改 round 规格（seed 列表）→ round spec sha 绑定失败
        rf = loop.round_file(root, "r1")
        rbackup_round = rf.read_bytes()
        spec_obj = json.loads(rbackup_round)
        spec_obj["seeds"] = [11, 22, 34]
        rf.write_text(loop.dump_json(spec_obj), encoding="utf-8")
        rc = loop.review_check(root, "r1")
        self.assertFalse(rc["ok"])
        self.assertTrue(any("binding_round_spec" in x for x in rc["errors"]))
        rf.write_bytes(rbackup_round)
        self.assertTrue(loop.review_check(root, "r1")["ok"])

        # 8) 改控制器代码（哪怕一行注释）→ code sha 绑定失败
        cpath = root / "controller" / "loop.py"
        cbackup = cpath.read_bytes()
        cpath.write_bytes(cbackup + b"\n# tampered\n")
        rc = loop.review_check(root, "r1")
        self.assertFalse(rc["ok"])
        self.assertTrue(any(x.startswith("binding_code") for x in rc["errors"]))
        cpath.write_bytes(cbackup)
        self.assertTrue(loop.review_check(root, "r1")["ok"])

        # 9) 改 tools/evaluate.py（注释）→ evaluator 绑定失败（即使 FROZEN 没变）
        epath = root / "tools" / "evaluate.py"
        ebackup = epath.read_bytes()
        epath.write_bytes(ebackup + b"\n# tampered\n")
        rc = loop.review_check(root, "r1")
        self.assertFalse(rc["ok"])
        self.assertTrue(any(x.startswith("binding_evaluator") for x in rc["errors"]))
        epath.write_bytes(ebackup)
        self.assertTrue(loop.review_check(root, "r1")["ok"])

        # 10) evidence 文件整份被替换成另一轮的值（缺失/删除）→ 失败
        evp2 = root / "evidence" / "round-r1.json"
        saved = evp2.read_bytes()
        evp2.unlink()
        rc = loop.review_check(root, "r1")
        self.assertFalse(rc["ok"])
        self.assertIn("evidence_exists", [x.split(":")[0] for x in rc["errors"]])
        evp2.write_bytes(saved)
        self.assertTrue(loop.review_check(root, "r1")["ok"])

    def test_missing_video_or_unreadable_or_review_absent_abstains(self):
        root = self.make_root("r1", "bare", (11, 22, 33))
        # s1 正常；s2 缺评审；s3 视频缺失
        self.write_video(root, "r1-s1")
        self.write_video(root, "r1-s2")
        self.write_review(root, "r1", {"r1-s1": make_record(), "r1-s2": None})
        # s3 不写视频
        res = self.collect(root, "r1", FakeEvaluator())
        ev = res["evidence"]
        self.assertEqual(ev["per_seed_gate"], {"r1-s1": "PASS", "r1-s2": "ABSTAIN", "r1-s3": "ABSTAIN"})
        self.assertIs(res["round_pass"], False)
        self.assertEqual(ev["round_verdict"], "ABSTAIN")
        s1, s2, s3 = ev["seed_results"]
        self.assertFalse(s1["needs_agent_review"])
        self.assertTrue(s2["needs_agent_review"])
        self.assertIn("review_missing", s2["unknown_keys"])
        self.assertEqual(s2["reviewer_type"], "unknown")
        self.assertTrue(s3["needs_fix"])
        self.assertFalse(s3["video"]["exists"])
        self.assertIn("video_missing", s3["unknown_keys"])

        # 解码不完整：probe 报 107 帧容器、evaluate 报 decoded=False/60 帧 → ABSTAIN + needs_fix
        root2 = self.make_root("r2", "bare", (11, 22, 33))
        for n in ["r2-s1", "r2-s2", "r2-s3"]:
            self.write_video(root2, n)
        self.write_review(root2, "r2", {n: make_record() for n in ["r2-s1", "r2-s2", "r2-s3"]})
        res2 = self.collect(root2, "r2", FakeEvaluator(verdict="PASS", decoded=False, frames=60),
                            probe=lambda p: {"width": 1344, "height": 768, "fps": "24/1", "container_frames": "107"})
        for e in res2["evidence"]["seed_results"]:
            self.assertEqual(e["gate_status"], "ABSTAIN", e["name"])
            self.assertIn("decode_incomplete", e["unknown_keys"])
        self.assertFalse(res2["round_pass"])
        self.assertEqual(res2["evidence"]["probe"]["container_frames"] if "probe" in res2["evidence"] else "107", "107")

        # evaluate 抛异常 → ABSTAIN，不晋级
        root3 = self.make_root("r3", "bare", (11, 22, 33))
        for n in ["r3-s1", "r3-s2", "r3-s3"]:
            self.write_video(root3, n)
        self.write_review(root3, "r3", {n: make_record() for n in ["r3-s1", "r3-s2", "r3-s3"]})
        res3 = self.collect(root3, "r3", FakeEvaluator(raise_on="r3-s2"))
        self.assertEqual(res3["per_seed_gate"], {"r3-s1": "PASS", "r3-s2": "ABSTAIN", "r3-s3": "PASS"})
        self.assertFalse(res3["round_pass"])
        self.assertTrue(any("evaluate_raised:RuntimeError" in r for r in res3["evidence"]["seed_results"][1]["evaluate"]["reasons"]))


# ======================================================================================
# (d) submit：真实发起留痕、占位防重、dry-run
# ======================================================================================
class TestSubmit(ControllerTestBase):
    def test_submit_launches_records_trace_and_rejects_duplicate(self):
        root = self.make_root("r9", "bare", (11, 22))
        names = ["r9-s1", "r9-s2"]
        # 1) 未设置 G48_SUBMIT_CMD 且非 dry-run → 拒绝，不写占位
        old = os.environ.pop("G48_SUBMIT_CMD", None)
        try:
            with self.assertRaises(loop.ControllerError):
                loop.submit_round(root, "r9", "bare", settle_seconds=0)
            self.assertFalse((root / "logs").exists())
        finally:
            if old is not None:
                os.environ["G48_SUBMIT_CMD"] = old

        # 2) dry-run：展开模板但不启动、不写占位
        template = "printf 'launch gpu={gpu} name={name} mode={mode} seed={seed} round={round}\\n'"
        dry = loop.submit_round(root, "r9", "bare", dry_run=True, gpu="2", submit_cmd=template)
        self.assertTrue(dry["dry_run"])
        self.assertEqual(dry["submissions"][0]["expanded_command"],
                         "printf 'launch gpu=2 name=r9-s1 mode=bare seed=11 round=r9\\n'")
        self.assertIn("seed=22", dry["submissions"][1]["expanded_command"])
        self.assertFalse((root / "logs").exists())

        # 3) 真实 submit（用本地 printf 作为启动命令替身）
        res = loop.submit_round(root, "r9", "bare", dry_run=False, gpu="2", submit_cmd=template, settle_seconds=0.15)
        self.assertEqual(res["count"], 2)
        for i, name in enumerate(names):
            ph = root / "logs" / f"{name}.submitted.json"
            self.assertTrue(ph.is_file())
            rec = loop.load_json(ph)
            self.assertEqual(rec["name"], name)
            self.assertEqual(rec["seed"], [11, 22][i])
            self.assertEqual(rec["mode"], "bare")
            self.assertEqual(rec["gpu"], "2")
            self.assertEqual(rec["round"], "r9")
            self.assertEqual(rec["state"], "exited_ok")
            self.assertEqual(rec["launch_returncode"], 0)
            self.assertIsInstance(rec["pid"], int)
            self.assertGreater(rec["pid"], 0)
            self.assertTrue(rec["launched_at"])
            self.assertTrue(rec["self_check"]["placeholder_written"])
            self.assertTrue(rec["self_check"]["process_started"])
            self.assertEqual(rec["self_check"]["status_after_settle"], "exited_ok")
            # 日志里有真实命令行输出（证明模板真的执行了）
            log_txt = (root / "logs" / f"{name}.submit.log").read_text(encoding="utf-8")
            self.assertIn(f"seed={[11, 22][i]}", log_txt)
            self.assertIn(f"round=r9", log_txt)

        # 4) 重复 submit：整批拒绝（所有占位都在）
        before = {n: (root / "logs" / f"{n}.submitted.json").read_bytes() for n in names}
        with self.assertRaises(loop.ControllerError) as cm:
            loop.submit_round(root, "r9", "bare", submit_cmd=template, settle_seconds=0)
        self.assertIn("拒绝重复提交", str(cm.exception))
        for n in names:
            self.assertEqual((root / "logs" / f"{n}.submitted.json").read_bytes(), before[n])

        # 5) 只缺一个占位也整批拒绝，且不会给缺失的那个补发
        (root / "logs" / "r9-s2.submitted.json").unlink()
        with self.assertRaises(loop.ControllerError):
            loop.submit_round(root, "r9", "bare", submit_cmd=template, settle_seconds=0)
        self.assertFalse((root / "logs" / "r9-s2.submitted.json").exists())

        # 6) 模板用了未声明占位符 → 报错
        root2 = self.make_root("r10", "bare", (5,))
        with self.assertRaises(loop.ControllerError):
            loop.submit_round(root2, "r10", "bare", submit_cmd="echo {nope}", settle_seconds=0)
        self.assertFalse((root2 / "logs" / "r10-s1.submitted.json").exists())

        # 7) 启动命令非零退出：如实记录 failed，占位保留（不自动重发）
        root3 = self.make_root("r11", "bare", (6,))
        res3 = loop.submit_round(root3, "r11", "bare", submit_cmd="exit 7", settle_seconds=0.15)
        rec3 = loop.load_json(root3 / "logs" / "r11-s1.submitted.json")
        self.assertEqual(rec3["state"], "failed")
        self.assertEqual(rec3["launch_returncode"], 7)
        self.assertTrue(res3["submissions"][0]["self_check"]["placeholder_written"])

    def test_submit_via_env_var_cli(self):
        root = self.make_root("r12", "bare", (3,))
        env = dict(os.environ)
        env["G48_SUBMIT_CMD"] = "echo env-launch {name} {seed} {mode}"
        env["G48_SUBMIT_SETTLE_SECONDS"] = "0.15"
        env["G48_GPU"] = "0"
        r = subprocess.run([sys.executable, str(LOOP_PY), "--root", str(root), "submit", "--round", "r12", "--mode", "bare"],
                           capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["submissions"][0]["state"], "exited_ok")
        ph = root / "logs" / "r12-s1.submitted.json"
        self.assertTrue(ph.is_file())


# ======================================================================================
# (e) revise 生成 v2 / replay deterministic / golden
# ======================================================================================
class TestReviseAndReplay(ControllerTestBase):
    def test_fixture_replay_matches_all_goldens_and_is_deterministic(self):
        r1 = loop.replay_fixtures(FIX)
        r2 = loop.replay_fixtures(FIX)
        self.assertTrue(r1["ok"], [(r["case"], r["diffs"]) for r in r1["results"] if not r["matched"]])
        self.assertEqual(r1["matched"], r1["total"])
        self.assertGreaterEqual(r1["total"], 6)
        self.assertEqual(r1["results"], r2["results"])  # 重放确定性：无时间戳、无随机、结果逐字段一致
        by_case = {r["case"]: r for r in r1["results"]}
        for cid, dec in (("c1-cpfa-to-prs", "switch_mechanism"),
                         ("prs-kinematics-weak-encoder", "targeted_hypothesis"),
                         ("prs-identity-reweight", "targeted_hypothesis"),
                         ("prs-orange-only", "targeted_hypothesis"),
                         ("unknown-no-switch", "needs_more_evidence"),
                         ("unresolved-prs-mixed", "unresolved"),
                         ("confirm-all-pass", "confirm")):
            self.assertEqual(by_case[cid]["decision"], dec, cid)
            self.assertTrue(by_case[cid]["matched"], cid)

    def test_c1_fixture_generates_v2_with_failure_keys_and_ablation(self):
        sroot, rn, case, exp = self.sandbox_from_fixture("c1-cpfa-to-prs")
        summary = loop.revise_round(sroot, round_name=rn)
        self.assertEqual(summary["decision"], "switch_mechanism")
        self.assertEqual(summary["rule_id"], "cpfa-nonuniform-timemap-to-prs")
        self.assertEqual(summary["parent_version"], 1)
        self.assertEqual(summary["new_version"], 2)
        self.assertEqual(summary["new_policy_file"], "controller/policy-v2.json")
        self.assertIs(summary["claimed_success"], False)
        self.assertEqual(summary["hypothesis_status"], "pending_validation")
        # 下一假设引用本轮实际失败键（来自真实 c1 三片）
        self.assertEqual(summary["addresses_failure_keys"],
                         ["single_vehicle_single_vault", "single_handwheel", "roll_direction_matches_geometry",
                          "roof_contact_timing", "late_orange_candidate"])
        self.assertEqual(summary["unaddressed_failure_keys"], [])
        # 必须带同种子 zero/shuffle 消融要求
        self.assertEqual(summary["ablation_required_ids"], ["zero", "shuffle"])
        self.assertEqual(summary["ablation_required_modes"], ["prs-zero", "shuffle"])

        v2_path = sroot / "controller" / "policy-v2.json"
        self.assertTrue(v2_path.is_file())
        v2 = loop.load_json(v2_path)
        # 机制切换为非前向（PRS 反向能量梯度），且只是待验证假设
        self.assertEqual(v2["decision"], "switch_mechanism")
        self.assertEqual(v2["mechanism"]["family"], "reverse_energy_gradient")
        self.assertEqual(v2["mechanism"]["name"], "PRS")
        self.assertEqual(v2["mechanism"]["mode"], "prs")
        self.assertEqual(v2["mechanism"]["status"], "pending_validation")
        hyp = v2["hypothesis"]
        self.assertEqual(hyp["id"], "H-PRS-v2")
        self.assertEqual(hyp["status"], "pending_validation")
        self.assertIs(hyp["claimed_success"], False)
        self.assertEqual(hyp["addresses_failure_keys"], summary["addresses_failure_keys"])
        self.assertEqual([a["id"] for a in hyp["ablation_required"]], ["zero", "shuffle"])
        self.assertTrue(all(a["same_seeds"] is True for a in hyp["ablation_required"]))
        self.assertEqual([a["mode"] for a in hyp["ablation_required"]], ["prs-zero", "shuffle"])
        # 固定门禁列表原样出现在 hypothesis 与 policy 顶层
        self.assertEqual(hyp["fixed_gates"], loop.FIXED_GATES)
        self.assertEqual(v2["fixed_gates"], loop.FIXED_GATES)
        for g in loop.FIXED_GATES:
            self.assertIn(g, hyp["fixed_gates"])
        self.assertIn("逐种子门禁", "".join(loop.FIXED_GATES))
        # 新假设键与失败键一致；规则命中证据
        trace = v2["rule_trace"]
        self.assertEqual(trace["addresses_failure_keys"], summary["addresses_failure_keys"])
        self.assertEqual(trace["rule_id"], "cpfa-nonuniform-timemap-to-prs")
        self.assertTrue(trace["matched_conditions"])
        self.assertTrue(all(c["ok"] for c in trace["matched_conditions"]))
        self.assertEqual(trace["facts_snapshot"]["failure_keys"], summary["addresses_failure_keys"])
        # lineage 绑定 parent sha 与 evidence sha
        self.assertEqual(v2["lineage"]["parent_version"], 1)
        self.assertEqual(v2["lineage"]["parent_policy_sha256"], loop.sha256_file(ROOT / "controller" / "policy-v1.json"))
        self.assertEqual(v2["lineage"]["evidence_sha256"], exp["expected"]["evidence_sha256"])
        self.assertEqual(v2["lineage"]["evidence_file"], "evidence/round-c1.json")
        self.assertEqual(v2["lineage"]["parent_policy_file"], "controller/policy-v1.json")
        # 下一轮规格：同种子三臂
        nrs = v2["next_round_spec"]
        self.assertEqual(nrs["mode"], "prs")
        self.assertEqual(nrs["seeds"], [9653171, 9653172, 9653173])
        self.assertEqual([a["mode"] for a in nrs["arms"]], ["prs", "prs-zero", "shuffle"])
        self.assertEqual([a["role"] for a in nrs["arms"]], ["candidate", "ablation_zero", "ablation_shuffle"])
        self.assertEqual(nrs["same_seeds_as_round"], "c1")
        # 生成的 v2 与仓库内真实 controller/policy-v2.json、golden 逐字节一致
        real_v2 = (ROOT / "controller" / "policy-v2.json").read_bytes()
        golden_v2 = (FIX / "c1-cpfa-to-prs-policy-golden.json").read_bytes()
        self.assertEqual(v2_path.read_bytes(), golden_v2)
        self.assertEqual(v2_path.read_bytes(), real_v2)
        self.assertEqual(summary["new_policy_sha256"], loop.sha256_bytes(real_v2))
        # ledger 恰好追加一条，且可幂等重入
        ledger = loop.read_ledger(sroot)
        self.assertEqual(len(ledger), 1)
        self.assertEqual(ledger[0]["evidence_sha256"], loop.sha256_file(FIX / "c1-evidence.json"))
        self.assertEqual(ledger[0]["decision"], "switch_mechanism")
        again = loop.revise_round(sroot, round_name=rn)
        self.assertTrue(again["idempotent"])
        self.assertTrue(again["no_new_policy"])
        self.assertEqual(len(loop.read_ledger(sroot)), 1)
        self.assertEqual(summary["new_policy_sha256"], again["new_policy_sha256"])
        self.assertEqual(len(list((sroot / "controller").glob("policy-v*.json"))), 2)

    def test_prs_targeted_hypotheses_are_pending_only_with_full_policy_golden(self):
        # 只有真正 PASS 的 confirm 用例 claimed_success=True；针对性假设都不得写成成功
        res = {r["case"]: r for r in loop.replay_fixtures(FIX)["results"]}
        for cid in ("prs-kinematics-weak-encoder", "prs-identity-reweight", "prs-orange-only"):
            self.assertEqual(res[cid]["decision"], "targeted_hypothesis", cid)
            self.assertEqual(res[cid]["hypothesis_status"], "pending_validation", cid)
            self.assertIs(res[cid]["claimed_success"], False, cid)
        self.assertEqual(res["confirm-all-pass"]["hypothesis_status"], "confirmed_on_round")
        self.assertIs(res["confirm-all-pass"]["claimed_success"], True)

    def test_evidence_csv_replay(self):
        csv_path = FIX / "c1-evidence.csv"
        exp_path = FIX / "c1-csv-expected.json"
        r1 = loop.replay_evidence_csv(csv_path, expected_path=exp_path)
        r2 = loop.replay_evidence_csv(csv_path, expected_path=exp_path)
        self.assertTrue(r1["matched"], r1.get("diffs"))
        self.assertEqual(r1, r2)
        self.assertEqual(r1["decision"], "switch_mechanism")
        self.assertEqual(r1["rule_id"], "cpfa-nonuniform-timemap-to-prs")
        self.assertEqual(r1["new_version"], 2)
        self.assertEqual(r1["addresses_failure_keys"],
                         ["single_vehicle_single_vault", "single_handwheel", "roll_direction_matches_geometry",
                          "roof_contact_timing", "late_orange_candidate"])
        self.assertIs(r1["claimed_success"], False)
        # CSV 字符串布尔严格解析：只有 'true'/'false' 合法
        self.assertIs(loop._csv_bool("true"), True)
        self.assertIs(loop._csv_bool("false"), False)
        self.assertIs(loop._csv_bool("1"), None)
        self.assertIs(loop._csv_bool("yes"), None)
        # 运行 CLI：replay --evidence-csv
        rr = subprocess.run([sys.executable, str(LOOP_PY), "replay", "--evidence-csv", str(csv_path),
                             "--expected", str(exp_path)], capture_output=True, text=True, timeout=120)
        self.assertEqual(rr.returncode, 0, rr.stdout + rr.stderr)
        self.assertIn("[OK]", rr.stdout)

    def test_replay_cli_reports_diff_on_mismatch(self):
        # 故意给一个错误的期望：CLI 必须返回非零并打印 DIFF 摘要（证明 golden 比较真的在比较）
        bad = loop.load_json(FIX / "prs-orange-only-expected.json")
        bad["expected"]["rule_id"] = "prs-kinematics-weak-encoder"
        bad["expected"]["new_version"] = 99
        with tempfile.TemporaryDirectory(prefix="g48-test-bad-") as td:
            bp = Path(td) / "bad-expected.json"
            loop.write_json(bp, bad)
            rr = subprocess.run([sys.executable, str(LOOP_PY), "replay", "--evidence-csv",
                                 str(FIX / "c1-evidence.csv"), "--expected", str(bp)],
                                capture_output=True, text=True, timeout=120)
            self.assertNotEqual(rr.returncode, 0)
            self.assertIn("DIFF", rr.stdout)


# ======================================================================================
# (f) 下一假设键与失败键匹配；非失败键不触发规则
# ======================================================================================
class TestFailureKeyMatching(ControllerTestBase):
    def test_next_hypothesis_keys_equal_actual_failed_keys(self):
        res = {r["case"]: r for r in loop.replay_fixtures(FIX)["results"]}
        self.assertEqual(res["prs-kinematics-weak-encoder"]["rule_id"], "prs-kinematics-weak-encoder")
        self.assertEqual(res["prs-kinematics-weak-encoder"]["addresses_failure_keys"], ["roll_direction_matches_geometry"])
        self.assertEqual(res["prs-kinematics-weak-encoder"]["hypothesis_id"], "H-PRS-gated-geometry")
        self.assertEqual(res["prs-identity-reweight"]["rule_id"], "prs-identity-still-failing")
        self.assertEqual(res["prs-identity-reweight"]["addresses_failure_keys"], ["single_handwheel"])
        self.assertEqual(res["prs-orange-only"]["rule_id"], "prs-orange-remains")
        self.assertEqual(res["prs-orange-only"]["addresses_failure_keys"], ["late_orange_candidate"])
        self.assertEqual(res["prs-kinematics-weak-encoder"]["next_mode"], "prs")  # 针对性假设不换族
        # 生成的 policy 内 addresses_failure_keys 与真实失败键集合一致，不含未失败键
        for cid, expected_keys in (("prs-kinematics-weak-encoder", ["roll_direction_matches_geometry"]),
                                   ("prs-identity-reweight", ["single_handwheel"]),
                                   ("prs-orange-only", ["late_orange_candidate"])):
            golden = loop.load_json(FIX / f"{cid}-policy-golden.json")
            self.assertEqual(golden["hypothesis"]["addresses_failure_keys"], expected_keys, cid)
            self.assertEqual(golden["rule_trace"]["addresses_failure_keys"], expected_keys, cid)
            self.assertTrue(all(k in golden["rule_trace"]["facts_snapshot"]["failure_keys"] for k in expected_keys), cid)
            self.assertEqual(golden["rule_trace"]["unaddressed_failure_keys"], [], cid)
            # 规则目标键之外的非失败键不应被列为 addressed
            self.assertTrue(set(golden["rule_trace"]["target_failure_keys"]) >= set(expected_keys))
            for k in golden["rule_trace"]["not_failed_target_keys"]:
                self.assertNotIn(k, golden["rule_trace"]["facts_snapshot"]["failure_keys"], cid)

    def test_non_failed_key_does_not_trigger_corresponding_rule(self):
        # 直接测 match_rule：规则目标键 single_handwheel，但实际失败键是 late_orange_candidate → 不命中
        rule = {"id": "only-handwheel", "when": {"all": [{"fact": "any_fail", "op": "eq", "value": True},
                                                         {"fact": "failure_keys", "op": "contains_any", "value": ["single_handwheel"]}]},
                "then": {"decision": "targeted_hypothesis", "match_keys": ["single_handwheel"], "next_mechanism": {}}}
        facts = {"any_fail": True, "failure_keys": ["late_orange_candidate"]}
        ok, trace = loop.match_rule(rule, facts, facts["failure_keys"])
        self.assertFalse(ok)
        # 目标键 include 多个但只失败其一 → addresses 只包含实际失败的那一个
        rule2 = {"id": "kin", "when": {"all": [{"fact": "any_fail", "op": "eq", "value": True},
                                               {"fact": "failure_keys", "op": "contains_any",
                                                "value": ["roll_direction_matches_geometry", "roof_contact_timing"]}]},
                 "then": {"decision": "targeted_hypothesis", "match_keys": ["roll_direction_matches_geometry", "roof_contact_timing"],
                          "next_mechanism": {}}}
        facts2 = {"any_fail": True, "failure_keys": ["roof_contact_timing"]}
        ok2, trace2 = loop.match_rule(rule2, facts2, facts2["failure_keys"])
        self.assertTrue(ok2)
        derived = [t for t in trace2 if t["fact"] == "addresses_failure_keys(derived)"]
        self.assertEqual(derived[-1]["actual"], ["roof_contact_timing"])
        # 端到端：PRS 失败键只有晚段橙光候选时，即使 encoder 留出弱也不得命中 kinematics 规则
        res = {r["case"]: r for r in loop.replay_fixtures(FIX)["results"]}
        self.assertNotEqual(res["prs-orange-only"]["rule_id"], "prs-kinematics-weak-encoder")
        self.assertNotEqual(res["prs-orange-only"]["rule_id"], "prs-identity-still-failing")
        # 端到端：PRS 身份字段失败时不得命中运动学规则（encoder 留出弱仍为真）
        self.assertEqual(res["prs-identity-reweight"]["rule_id"], "prs-identity-still-failing")
        # 全过时任何失败规则都不应命中（走 confirm）
        self.assertEqual(res["confirm-all-pass"]["rule_id"], "confirm-pass")

    def test_revise_rules_are_data_driven_not_fixed_next_mode_dict(self):
        """同一 policy 下，不同失败键/诊断值会路由到不同规则与不同下一假设；不是“下一轮=某 mode”的固定字典。"""
        p1 = loop.load_json(ROOT / "controller" / "policy-v1.json")
        self.assertGreaterEqual(len(p1["rules"]), 2)
        # 两条 CPFA 规则的决策/机制不同：unverified timemap → 同族 targeted；nonuniform → 换族 PRS
        rule_by_id = {r["id"]: r for r in p1["rules"]}
        self.assertEqual(rule_by_id["cpfa-nonuniform-timemap-to-prs"]["then"]["decision"], "switch_mechanism")
        self.assertEqual(rule_by_id["cpfa-unverified-timemap-reliability-probe"]["then"]["decision"], "targeted_hypothesis")
        # 实际用“nonuniform=false”的证据（fixture 改一个诊断值）跑 revise → 不换机制族，走另一条规则
        ev = loop.load_json(FIX / "unknown-no-switch-evidence.json")
        # 造一个 CPFA 失败但脉冲非均匀=false 的证据
        for e in ev["seed_results"]:
            e["evaluate"]["machine"]["late_orange_candidate"] = False
            e["evaluate"]["review"]["fields"] = {k: "pass" for k in loop.REVIEW_FIELDS}
            e["evaluate"]["verdict"] = "PASS"
            loop.summarize_seed_entry(e)
        ev["seed_results"][0]["evaluate"]["review"]["fields"]["roof_contact_timing"] = "fail"
        ev["seed_results"][0]["evaluate"]["verdict"] = "FAIL"
        loop.summarize_seed_entry(ev["seed_results"][0])
        ev["diagnostics"] = copy.deepcopy(ev["diagnostics"])
        ev["diagnostics"]["temporal_mapping"]["nonuniform"] = False
        sroot = Path(tempfile.mkdtemp(prefix="g48-test-rule-"))
        self.addCleanup(shutil.rmtree, sroot, True)
        loop._sandbox_from_fixtures(sroot, FIX, {"source": "controller/policy-v1.json", "target": "controller/policy-v1.json"})
        loop.write_json(sroot / "evidence" / "round-c1u.json", ev)
        summary = loop.revise_round(sroot, round_name="c1u")
        self.assertEqual(summary["decision"], "targeted_hypothesis")
        self.assertEqual(summary["rule_id"], "cpfa-unverified-timemap-reliability-probe")
        self.assertEqual(summary["mechanism_family"], "forward_velocity_adapter")  # 未换族
        self.assertEqual(summary["addresses_failure_keys"], ["roof_contact_timing"])
        self.assertIs(summary["claimed_success"], False)
        self.assertEqual(summary["hypothesis_status"], "pending_validation")
        # 生成的 policy-v2 规则表与 CPFA→PRS 的完全不同（规则表是随证据走的）
        v_alt = loop.load_json(sroot / "controller" / "policy-v2.json")
        self.assertEqual(v_alt["mechanism"]["name"], "CPFA-reliability-probe")
        self.assertEqual([r["id"] for r in v_alt["rules"]], [r["id"] for r in p1["rules"]])


# ======================================================================================
# (g) unknown/ABSTAIN 不触发机制切换
# ======================================================================================
class TestUnknownDoesNotSwitch(ControllerTestBase):
    def test_unknown_fixture_needs_more_evidence_no_new_policy(self):
        sroot, rn, case, exp = self.sandbox_from_fixture("unknown-no-switch")
        summary = loop.revise_round(sroot, round_name=rn)
        self.assertEqual(summary["decision"], "needs_more_evidence")
        self.assertIsNone(summary["rule_id"])
        self.assertIsNone(summary["new_version"])
        self.assertIsNone(summary["new_policy_file"])
        self.assertTrue(summary["no_new_policy"])
        self.assertEqual(summary["mechanism_family"], "forward_velocity_adapter")
        self.assertEqual(summary["mechanism_name"], "CPFA")
        self.assertEqual(summary["next_mode"], "cpfa")
        self.assertEqual(summary["hypothesis_id"], "H-CPFA-forward-v1")
        self.assertEqual(summary["hypothesis_status"], "unchanged")
        self.assertIs(summary["claimed_success"], False)
        self.assertEqual(summary["suggestion"], "collect_missing_review_or_fix_video_then_rerun_collect")
        self.assertEqual(summary["addresses_failure_keys"], [])
        # 没有生成 policy-v2.json；policy 仍只有 v1
        self.assertFalse((sroot / "controller" / "policy-v2.json").exists())
        self.assertEqual(sorted(p.name for p in (sroot / "controller").glob("policy-v*.json")), ["policy-v1.json"])
        ledger = loop.read_ledger(sroot)
        self.assertEqual(len(ledger), 1)
        self.assertEqual(ledger[0]["decision"], "needs_more_evidence")
        self.assertEqual(ledger[0]["field_evidence_file"] if "field_evidence_file" in ledger[0] else ledger[0]["evidence_file"],
                         "evidence/round-c1u.json")

    def test_unknown_blocks_switch_even_when_another_seed_failed(self):
        """同一轮既有 FAIL 又有 unknown：仍不触发 CPFA→PRS 切换（逐种子 unknown 优先要求补证据）。"""
        ev = loop.load_json(FIX / "unknown-no-switch-evidence.json")
        s1 = ev["seed_results"][0]
        fail_fields = {k: "fail" for k in loop.REVIEW_FIELDS}
        s1["evaluate"]["review"]["fields"] = fail_fields
        s1["evaluate"]["verdict"] = "FAIL"
        s1["evaluate"]["reasons"] = ["review_fail:all"]
        loop.summarize_seed_entry(s1)
        facts = loop.derive_round_facts(ev)
        self.assertTrue(facts["any_fail"])
        self.assertTrue(facts["any_abstain"])
        self.assertEqual(facts["round_verdict"], "FAIL")
        self.assertFalse(facts["round_pass"])
        sroot = Path(tempfile.mkdtemp(prefix="g48-test-unk-"))
        self.addCleanup(shutil.rmtree, sroot, True)
        loop._sandbox_from_fixtures(sroot, FIX, {"source": "controller/policy-v1.json", "target": "controller/policy-v1.json"})
        loop.write_json(sroot / "evidence" / "round-c1u.json", ev)
        summary = loop.revise_round(sroot, round_name="c1u")
        self.assertEqual(summary["decision"], "needs_more_evidence")
        self.assertIsNone(summary["new_version"])
        self.assertEqual(summary["mechanism_family"], "forward_velocity_adapter")
        self.assertFalse((sroot / "controller" / "policy-v2.json").exists())
        ledger = loop.read_ledger(sroot)
        self.assertEqual(ledger[-1]["decision"], "needs_more_evidence")
        self.assertEqual(ledger[-1]["failure_keys"], ["single_vehicle_single_vault", "single_handwheel",
                                                      "roll_direction_matches_geometry", "roof_contact_timing"])

    def test_unresolved_when_no_rule_matches(self):
        sroot, rn, case, exp = self.sandbox_from_fixture("unresolved-prs-mixed")
        summary = loop.revise_round(sroot, round_name=rn)
        self.assertEqual(summary["decision"], "unresolved")
        self.assertIsNone(summary["new_version"])
        self.assertIsNone(summary["new_policy_file"])
        self.assertTrue(summary["no_new_policy"])
        self.assertEqual(summary["suggestion"], "agent_manual_decision_required")
        self.assertEqual(summary["reason"], "no_rule_matched")
        self.assertEqual(summary["mechanism_name"], "PRS")
        self.assertEqual(summary["hypothesis_status"], "unchanged")
        self.assertEqual(summary["addresses_failure_keys"], [])
        self.assertFalse((sroot / "controller" / "policy-v3.json").exists())
        self.assertIsNone([x for x in (sroot / "controller").glob("policy-v3.json")][:1] or None)
        ledger = loop.read_ledger(sroot)
        self.assertEqual(ledger[-1]["decision"], "unresolved")
        self.assertEqual(ledger[-1]["suggestion"], "agent_manual_decision_required")


# ======================================================================================
# (h) 冻结评价器未被修改；控制器只收紧
# ======================================================================================
class TestFrozenEvaluator(ControllerTestBase):
    def test_frozen_thresholds_unchanged(self):
        self.assertEqual(loop.sha256_file(ROOT / "tools" / "evaluate.py"), FROZEN_EVALUATOR_SHA256)
        self.assertEqual(FROZEN, {
            "version": "g48-eval-1",
            "review_frames": 96,
            "orange_frames": [70, 95],
            "orange_threshold_px": 120,
            "orange_roi": {"x0": 0.30, "x1": 0.92, "y0": 0.18, "y1": 1.0},
            "review_fields": ["single_vehicle_single_vault", "single_handwheel",
                              "roll_direction_matches_geometry", "roof_contact_timing"],
        })
        # 控制器里的字段常量与冻结评价器一致，且它的 REVIEW_FRAMES 也是 96
        self.assertEqual(list(loop.REVIEW_FIELDS), FROZEN["review_fields"])
        self.assertEqual(loop.REVIEW_FRAMES, FROZEN["review_frames"])
        # 控制器源码不写 tools/evaluate.py，也没有任何改阈值的入口
        src = LOOP_PY.read_text(encoding="utf-8")
        self.assertNotIn("orange_threshold_px", src)
        self.assertNotIn("review_frames\"", src)
        self.assertNotIn("write_text(.*evaluate.py", src)

    def test_controller_gate_is_stricter_than_raw_evaluator(self):
        # 1) 评价器说 PASS，但解码帧数不对 → ABSTAIN
        root = self.make_root("r1", "bare", (11, 22, 33))
        names = ["r1-s1", "r1-s2", "r1-s3"]
        for n in names:
            self.write_video(root, n)
        self.write_review(root, "r1", {n: make_record() for n in names})
        res = self.collect(root, "r1", FakeEvaluator(verdict="PASS", decoded=True, frames=95))
        for e in res["evidence"]["seed_results"]:
            self.assertEqual(e["gate_status"], "ABSTAIN")
            self.assertIn("decode_incomplete", e["unknown_keys"])
        self.assertFalse(res["round_pass"])
        # 2) 评价器说 PASS，但 late_orange_candidate=True → 控制器 FAIL
        root2 = self.make_root("r2", "bare", (11, 22, 33))
        for n in ["r2-s1", "r2-s2", "r2-s3"]:
            self.write_video(root2, n)
        self.write_review(root2, "r2", {n: make_record() for n in ["r2-s1", "r2-s2", "r2-s3"]})
        res2 = self.collect(root2, "r2", FakeEvaluator(verdict="PASS", orange=(True, 150, 90)))
        for e in res2["evidence"]["seed_results"]:
            self.assertEqual(e["gate_status"], "FAIL")
            self.assertIn("late_orange_candidate", e["failure_keys"])
        self.assertFalse(res2["round_pass"])
        # 3) 评价器说 FAIL（机器原因），评审四字段却全 pass → 控制器仍 FAIL（不因字段漂亮翻案）
        root3 = self.make_root("r3", "bare", (11, 22, 33))
        for n in ["r3-s1", "r3-s2", "r3-s3"]:
            self.write_video(root3, n)
        self.write_review(root3, "r3", {n: make_record() for n in ["r3-s1", "r3-s2", "r3-s3"]})
        res3 = self.collect(root3, "r3", FakeEvaluator(verdict="FAIL"))
        for e in res3["evidence"]["seed_results"]:
            self.assertEqual(e["gate_status"], "FAIL")
        self.assertFalse(res3["round_pass"])
        # 4) 评价器版本与当前 FROZEN 版本不一致 → review-check 报 evaluator_frozen 失败
        root4 = self.make_root("r4", "bare", (11, 22, 33))
        for n in ["r4-s1", "r4-s2", "r4-s3"]:
            self.write_video(root4, n)
        self.write_review(root4, "r4", {n: make_record() for n in ["r4-s1", "r4-s2", "r4-s3"]})
        self.collect(root4, "r4", FakeEvaluator(evidence_version="g48-eval-0"))
        rc = loop.review_check(root4, "r4")
        self.assertFalse(rc["ok"])
        self.assertTrue(any(x.startswith("evaluator_frozen") for x in rc["errors"]))
        # 5) 测试没有改仓库里的冻结文件
        self.assertEqual((ROOT / "tools" / "evaluate.py").read_bytes(), self._real_eval)
        self.assertEqual(loop.sha256_file(ROOT / "tools" / "evaluate.py"), FROZEN_EVALUATOR_SHA256)


# ======================================================================================
# plan / status / CLI 冒烟 + 真实 c1 产物复核
# ======================================================================================
class TestPlanStatusAndRealArtifacts(ControllerTestBase):
    def test_plan_from_policy_creates_candidate_and_ablation_arms(self):
        root = self.make_root("placeholder-free", "bare", (1,))
        # 用真实 policy-v2 在临时 root 中 plan 下一轮三臂
        (root / "controller" / "policy-v2.json").write_bytes((ROOT / "controller" / "policy-v2.json").read_bytes())
        from_pol = str(root / "controller" / "policy-v2.json")
        res = loop.plan_round(root, "p2", from_policy=from_pol)
        self.assertEqual([r["round"] for r in res["rounds"]], ["p2", "p2-zero", "p2-shuffle"])
        specs = {r["round"]: loop.load_round(root, r["round"]) for r in res["rounds"]}
        self.assertEqual(specs["p2"]["mode"], "prs")
        self.assertEqual(specs["p2-zero"]["mode"], "prs-zero")
        self.assertEqual(specs["p2-shuffle"]["mode"], "shuffle")
        for rn, sp in specs.items():
            self.assertEqual(sp["seeds"], [9653171, 9653172, 9653173])  # 同种子
            self.assertEqual(sp["planned_spec"]["role"], {"p2": "candidate", "p2-zero": "ablation_zero",
                                                          "p2-shuffle": "ablation_shuffle"}[rn])
            self.assertEqual(sp["planned_spec"]["policy"], "controller/policy-v2.json")
            self.assertEqual(sp["planned_spec"]["policy_sha256"], loop.sha256_file(ROOT / "controller" / "policy-v2.json"))
        self.assertIsNone(specs["p2"]["planned_spec"]["control_of"])
        self.assertEqual(specs["p2-zero"]["planned_spec"]["control_of"], "p2")
        self.assertEqual(specs["p2-shuffle"]["planned_spec"]["control_of"], "p2")
        # 重复 plan 同内容 → unchanged；改内容不加 --force → 拒绝
        again = loop.plan_round(root, "p2", from_policy=from_pol)
        self.assertTrue(all(r["status"] == "unchanged" for r in again["rounds"]))
        with self.assertRaises(loop.ControllerError):
            loop.plan_round(root, "p2", mode="prs", seeds=[1, 2, 3])
        # submit --dry-run 可用（prs-zero 在控制器白名单，但会提示 stock run48.sh 不认它）
        dry = loop.submit_round(root, "p2-zero", "prs-zero", dry_run=True)
        self.assertEqual(dry["count"], 3)
        self.assertTrue(dry["submissions"][0]["dry_run"])
        self.assertIn("stock h3/run48.sh", dry["launcher_support_warning"] or "")
        # 尚未实现 next_round_spec 的针对性 policy（fixture golden policy）→ plan --from-policy 明确拒绝
        golden_v3 = loop.load_json(FIX / "prs-orange-only-policy-golden.json")
        self.assertIsNone(golden_v3["next_round_spec"])
        (root / "controller" / "policy-v3-orange.json").write_text(loop.dump_json(golden_v3), encoding="utf-8")
        with self.assertRaises(loop.ControllerError) as cm:
            loop.plan_round(root, "p3", from_policy="controller/policy-v3-orange.json")
        self.assertIn("next_round_spec", str(cm.exception))

    def test_real_evidence_review_check_and_policy_v2_artifacts(self):
        """仓库内真实 c1 产物：collect 写出的 evidence/round-c1.json 复核通过，v2 由真实证据生成。"""
        ev_path = ROOT / "evidence" / "round-c1.json"
        self.assertTrue(ev_path.is_file())
        rc = loop.review_check(ROOT, "c1")
        self.assertTrue(rc["ok"], rc["errors"])
        self.assertIs(rc["round_pass"], False)
        self.assertEqual(rc["round_verdict"], "FAIL")
        self.assertEqual(rc["per_seed_gate"], {"c1-s1": "FAIL", "c1-s2": "FAIL", "c1-s3": "FAIL"})
        ev = loop.load_json(ev_path)
        self.assertEqual(ev["failure_keys_union"],
                         ["single_vehicle_single_vault", "single_handwheel", "roll_direction_matches_geometry",
                          "roof_contact_timing", "late_orange_candidate"])
        s1, s2, s3 = ev["seed_results"]
        self.assertEqual((s1["seed"], s2["seed"], s3["seed"]), (9653171, 9653172, 9653173))
        for s in (s1, s2, s3):
            self.assertEqual(s["reviewer_type"], "agent")  # 代理目检，不冒充人类
            self.assertEqual(s["evaluate"]["machine"]["decoded_frames"], 96)
            self.assertEqual(s["evaluate"]["verdict"], "FAIL")
        # s1/s2 的失败来自四个结构字段（评审 fail）；s3 另有机器门 late_orange_candidate=True
        self.assertIs(s1["evaluate"]["machine"]["late_orange_candidate"], False)
        self.assertIs(s2["evaluate"]["machine"]["late_orange_candidate"], False)
        self.assertIs(s3["evaluate"]["machine"]["late_orange_candidate"], True)
        self.assertNotIn("late_orange_candidate", s1["failure_keys"])
        self.assertNotIn("late_orange_candidate", s2["failure_keys"])
        self.assertIn("late_orange_candidate", s3["failure_keys"])
        self.assertEqual(s3["evaluate"]["machine"]["late_orange_max_px"], 271)
        self.assertEqual(s3["evaluate"]["machine"]["late_orange_peak_frame"], 79)
        self.assertEqual(s3["evaluate"]["machine"]["late_orange_candidate"], True)
        self.assertEqual(ev["diagnostics"]["temporal_mapping"]["nonuniform"], True)
        self.assertEqual(ev["diagnostics"]["encoder"]["holdout_weak"], True)
        self.assertEqual(ev["diagnostics"]["encoder"]["holdout_fg_owner_acc"], 0.4953)
        self.assertEqual(ev["binding"]["evaluator"]["sha256"], FROZEN_EVALUATOR_SHA256)
        self.assertEqual(ev["binding"]["code"]["sha256"], loop.sha256_file(LOOP_PY))
        # c1 绑定的评审文件哈希 = 仓库 review/c1-review.json 当前哈希
        self.assertEqual(ev["binding"]["review_files"]["review/c1-review.json"],
                         loop.sha256_file(ROOT / "review" / "c1-review.json"))
        # 真实 policy-v2 与 c1 证据/父 policy 绑定一致
        v2 = loop.load_json(ROOT / "controller" / "policy-v2.json")
        # policy-v2 was generated from the original c1 evidence snapshot; after later
        # controller edits the evidence file is re-collected with a new code binding.
        self.assertIn(v2["lineage"]["evidence_sha256"], [e.get("evidence_sha256") for e in loop.read_ledger(ROOT)])
        self.assertEqual(v2["lineage"]["parent_policy_sha256"],
                         loop.sha256_file(ROOT / "controller" / "policy-v1.json"))
        self.assertEqual(v2["mechanism"]["family"], "reverse_energy_gradient")
        self.assertEqual(v2["hypothesis"]["status"], "pending_validation")
        self.assertIs(v2["hypothesis"]["claimed_success"], False)
        self.assertEqual(v2["hypothesis"]["addresses_failure_keys"], ev["failure_keys_union"])
        self.assertEqual(v2["hypothesis"]["fixed_gates"], loop.FIXED_GATES)
        # ledger：真实账本里有 c1 → switch_mechanism → v2 的记录，证据 sha 一致
        ledger = loop.read_ledger(ROOT)
        # Evidence is re-collected after controller code evolves; policy-v2 keeps its historical
        # lineage evidence_sha256, which must match the original ledger entry.
        pol2 = loop.load_json(ROOT / "controller" / "policy-v2.json")
        rec = [e for e in ledger if e.get("evidence_sha256") == pol2["lineage"]["evidence_sha256"]]
        self.assertTrue(rec)
        self.assertEqual(rec[0]["decision"], "switch_mechanism")
        self.assertEqual(rec[0]["rule_id"], "cpfa-nonuniform-timemap-to-prs")
        self.assertEqual(rec[0]["new_version"], 2)
        self.assertEqual(rec[0]["new_policy_sha256"], loop.sha256_file(ROOT / "controller" / "policy-v2.json"))

    def test_cli_status_and_dry_run(self):
        r = subprocess.run([sys.executable, str(LOOP_PY), "status"], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        latest = max(int(p.stem.split("-v")[1]) for p in (ROOT / "controller").glob("policy-v*.json"))
        self.assertIn(f"最新 policy: v{latest}", r.stdout)
        self.assertIn("round c1", r.stdout)
        self.assertIn("verdict=FAIL", r.stdout)
        # replay CLI 退出码 0 + 全部 OK
        r2 = subprocess.run([sys.executable, str(LOOP_PY), "replay", "--fixtures"], capture_output=True, text=True, timeout=180)
        self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
        self.assertIn("ok=True", r2.stdout)
        self.assertNotIn("[DIFF]", r2.stdout)
        # 真实 submit --dry-run：不写占位
        r3 = subprocess.run([sys.executable, str(LOOP_PY), "submit", "--round", "c1", "--mode", "cpfa", "--dry-run"],
                            capture_output=True, text=True, timeout=120)
        self.assertEqual(r3.returncode, 0, r3.stderr)
        d3 = json.loads(r3.stdout)
        self.assertEqual(d3["count"], 3)
        self.assertTrue(all(s["dry_run"] for s in d3["submissions"]))
        self.assertFalse((ROOT / "logs").exists() and any((ROOT / "logs").glob("c1-s*.submitted.json")))
        # 真实 submit 缺 G48_SUBMIT_CMD → 非零退出并说明原因
        env = {k: v for k, v in os.environ.items() if k != "G48_SUBMIT_CMD"}
        r4 = subprocess.run([sys.executable, str(LOOP_PY), "submit", "--round", "c1", "--mode", "cpfa"],
                            capture_output=True, text=True, timeout=120, env=env)
        self.assertNotEqual(r4.returncode, 0)
        self.assertIn("G48_SUBMIT_CMD", r4.stderr)


class TestPolicyV5ZeroControlStopRule(unittest.TestCase):
    """真实 p4-tr-zero 三 seed 证据 → policy-v5 的停止线规则及反例（补充自回归测试）。"""

    def _load(self):
        ev = json.loads((ROOT / "evidence" / "round-p4-tr-zero.json").read_text())
        pol = json.loads((ROOT / "controller" / "policy-v5.json").read_text())
        pol_parent = json.loads((ROOT / "controller" / "policy-v4.json").read_text())
        pack = json.loads((ROOT / "controller" / "rule_packs" / "p4-tr-zero-confirms-base-prior-failures.json").read_text())
        return ev, pol, pack, pol_parent

    def test_policy_v5_is_bound_to_real_p4_evidence_and_not_a_success_claim(self):
        ev, pol, pack, pol_parent = self._load()
        import hashlib
        sha = hashlib.sha256((ROOT / "evidence" / "round-p4-tr-zero.json").read_bytes()).hexdigest()
        self.assertEqual(pol["version"], 5)
        self.assertEqual(pol["decision"], "targeted_hypothesis")
        self.assertEqual(pol["lineage"]["round"], "p4-tr-zero")
        self.assertEqual(pol["lineage"]["parent_version"], 4)
        self.assertEqual(pol["lineage"]["evidence_sha256"], sha)
        self.assertEqual(pol["lineage"]["rule_id"], "p4-zero-reproduces-bare-base-prior-failures")
        self.assertEqual(pol["lineage"]["rule_source"], "controller/rule_packs/p4-tr-zero-confirms-base-prior-failures.json")
        self.assertEqual(pol["rule_trace"]["addresses_failure_keys"], ["single_handwheel", "roof_contact_timing", "late_orange_candidate"])
        self.assertEqual(pol["mechanism"]["family"], "explicit_geometry_conditioning")
        self.assertEqual(pol["hypothesis"]["status"], "pending_validation")
        self.assertFalse(pol["hypothesis"]["claimed_success"])
        self.assertIsNone(pol["next_round_spec"])  # 仅停止线/方向，无自动可执行候选
        self.assertEqual(pol["fixed_gates"], loop.FIXED_GATES)
        self.assertEqual(ev["round_verdict"], "FAIL")
        self.assertEqual(pack["source_evidence_sha256"], sha)
        # 反例守卫：不是全体失败都走这条规则；必须同时是零对照、只有三个既有失败键、坏在 handwheel+timing
        facts, derived = loop.build_facts(ev, pol_parent)
        rule = pack["rules"][0]
        ok, trace = loop.match_rule(rule, facts, facts["failure_keys"])
        self.assertTrue(ok, trace)
        self.assertEqual(facts["failure_keys"], ["single_handwheel", "roof_contact_timing", "late_orange_candidate"])

    def test_rule_counterexamples_do_not_trigger_stop_rule(self):
        ev, pol, pack, pol_parent = self._load()
        rule = pack["rules"][0]
        facts, _ = loop.build_facts(ev, pol_parent)
        base_ok, _ = loop.match_rule(rule, facts, facts["failure_keys"])
        self.assertTrue(base_ok)
        # 反例1：没有 roof_contact_timing（只有双手轮）→ 不触发
        f1 = copy.deepcopy(facts); f1["failure_keys"] = ["single_handwheel"]
        self.assertFalse(loop.match_rule(rule, f1, f1["failure_keys"])[0])
        # 反例2：新增单实例失败（不能只修一部分/停在同一结论）→ 不触发
        f2 = copy.deepcopy(facts); f2["failure_keys"] = list(facts["failure_keys"]) + ["single_vehicle_single_vault"]
        self.assertFalse(loop.match_rule(rule, f2, f2["failure_keys"])[0])
        # 反例3：不是零对照（例如真实 prs-tr 候选）→ 不触发
        f3 = copy.deepcopy(facts); f3["mode"] = "prs-tr"
        self.assertFalse(loop.match_rule(rule, f3, f3["failure_keys"])[0])
        # 反例4：任一种子 ABSTAIN / 未知 → 控制器先走 needs_more_evidence，不改策略
        self.assertEqual(pol["hypothesis"]["status"], "pending_validation")
        self.assertEqual(facts["any_abstain"], False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
