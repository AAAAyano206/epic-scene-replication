#!/usr/bin/env python3
"""G51 executable, hash-bound RSI gate (no network; replayable).

Roles are explicit: the agent writes algorithms/tests; the coordinator is the only blind
visual reviewer. This controller never measures pixels to call a video a pass. It checks
artifact hashes/decode, consumes the coordinator-transcribed review, applies the frozen
hard gates, records negative controls honestly, and only authorizes G2 when a REAL G1
failure class is mapped to a declared, hash-verified algorithm/code change with passing
unit/contract tests. Parameter-only or rollback/duplicate submissions are refused.

Commands:
  python3 .../controller/loop.py --selftest
  python3 .../controller/loop.py --plan-check g1
  python3 .../controller/loop.py --gen g1
  python3 .../controller/loop.py --allow-g2
"""
from __future__ import annotations
import argparse, hashlib, json, math, sys, subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT_DEFAULT = Path(__file__).resolve().parents[3]
G51_REL = Path("research/2026-12-24-g51")
SEEDS = [9653171, 9653172, 9653173]
ARMS = ["rebound", "nospark"]
FIELDS = ["single_vehicle_single_vault", "single_handwheel", "roll_direction_matches_geometry",
          "roof_contact_timing", "photographic_appearance_preserved",
          "left_door_old_injury_local_preserved", "roof_plastic_residual_persists_after_rebound",
          "inverted_long_slide_present"]
# The three added hard vetoes are from the original G51 acceptance direction, not new criteria:
# left-door old damage stays frozen in its own local frame after first vault contact; roof residual
# persists after elastic rebound; inverted slide remains through F56-84. Unknown never passes.
APPEARANCE = FIELDS[-1]
FATAL = {"decode_failed", "media_hash_mismatch", "plan_incomplete", "missing_review", "duplicate_video", "not_blind_mapped"}
CONF_OK = {"high", "medium"}

def now(): return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def sha_file(p: Path):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()
def read_json(p: Path):
    try: return json.loads(p.read_text())
    except Exception: return None
def write_json(p: Path, o):
    p.parent.mkdir(parents=True, exist_ok=True); tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(o, indent=2, ensure_ascii=False) + "\n"); tmp.replace(p)

def decode_check(path: Path) -> dict:
    if not path.is_file(): return {"decoded": False, "error": "missing"}
    try:
        import cv2
        cap = cv2.VideoCapture(str(path)); n = 0; wh = None
        while True:
            ok, im = cap.read()
            if not ok: break
            n += 1
            if im is not None: wh = [int(im.shape[1]), int(im.shape[0])]
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0); cap.release()
        return {"decoded": n > 0, "readable_frames": n, "fps_cv": round(fps, 3), "width_height": wh, "sha256": sha_file(path)}
    except Exception as e:
        return {"decoded": False, "error": f"decode_check: {e}"}

def classify(task: dict, review: dict | None, probe: dict, bound: dict | None = None) -> tuple[dict, list[str], list[str]]:
    """Pure classifier. Unknown/low is never promoted to pass. Reversed-looking action is not forward."""
    arm = task["arm"]; fail = []; unk = []
    if not probe.get("decoded") or probe.get("readable_frames") != 96 or abs(float(probe.get("fps_cv") or 0) - 24) > .01:
        fail.append("decode_failed")
    if bound is not None and probe.get("decoded") and probe.get("sha256") != bound.get("media_sha256"):
        fail.append("media_hash_mismatch")
    row = {"task": task["name"], "arm": arm, "seed": task["seed"], "decode": probe, "bindings": bound or {}}
    if review is None:
        fail.append("missing_review"); row.update(failures=sorted(set(fail)), unknown=[], verdict=None); return row, sorted(set(fail)), []
    f = review.get("fields") or {}; conf = review.get("confidence"); signed = review.get("signed_roll_visual")
    if review.get("verdict") != "pass": fail.append("coordinator_not_pass")
    for k in FIELDS:
        if f.get(k) == "fail": fail.append(k)
        elif f.get(k) != "pass": unk.append(k)
    if conf not in CONF_OK: fail.append("low_or_uncertain_confidence")
    if review.get("condition_direction_matches") != "pass": fail.append("condition_direction_matches")
    if signed != "clockwise": fail.append("direction_not_clockwise")
    if arm == "rebound":
        if review.get("ground_spark_readout") != "pass": fail.append("ground_spark_readout")
    else:
        if review.get("ground_spark_readout") != "absent_expected":
            fail.append("nospark_control_toggle_not_confirmed")
    fail += list(review.get("failure_keys") or [])
    row.update(verdict=review.get("verdict"), confidence=conf, signed_roll_visual=signed, fields=f,
               ground_spark_readout=review.get("ground_spark_readout"), failures=sorted(set(fail)), unknown=sorted(set(unk)),
               director_reason=review.get("reason"), failure_evidence=review.get("evidence", []), blind_reason=review.get("reason"))
    return row, sorted(set(fail)), sorted(set(unk))

def decision(gen: str, rows: dict, plan: dict, review_meta: dict):
    integrity = any(set(r["failures"] + r["unknown"]) & FATAL for r in rows.values())
    if integrity: return "STOP_INTEGRITY", {"integrity_failures": sorted(set().union(*(set(r["failures"]) | set(r["unknown"]) for r in rows.values())) & FATAL)}
    per = {}
    for seed in SEEDS:
        r = next((r for r in rows.values() if r["seed"] == seed and r["arm"] == "rebound"), None)
        n = next((r for r in rows.values() if r["seed"] == seed and r["arm"] == "nospark"), None)
        rp = bool(r and not r["failures"] and not r["unknown"] and r["verdict"] == "pass")
        np_ = bool(n and not n["failures"] and not n["unknown"] and n["verdict"] == "pass")
        per[str(seed)] = {"rebound_hard_pass": rp, "nospark_control_hard_pass": np_}
    all_r = all(v["rebound_hard_pass"] for v in per.values()); all_n = all(v["nospark_control_hard_pass"] for v in per.values())
    primary_supported = all_r and not bool(review_meta.get("primary_verdict_denied"))
    attribution = primary_supported and all_n and not bool(review_meta.get("attribution_denied"))
    res = {"per_seed": per, "all_three_rebound_hard_pass": all_r, "all_three_nospark_controls_hard_pass": all_n,
           "primary_supported": primary_supported, "counterfactual_attribution_supported": attribution,
           "review_denials": {k: review_meta.get(k) for k in ("primary_verdict_denied", "attribution_denied")},
           "decision_rule": "coordinator blind review alone decides visual pass; controller only applies frozen gates"}
    if gen == "g1":
        if attribution: return "RELEASE_G1_SUPPORTED", res
        actual = sorted(set().union(*(set(r["failures"]) | set(r["unknown"]) for r in rows.values())))
        res["actual_failure_keys"] = actual
        res["next_step"] = "write g2-method-report.md + new algorithm/code/tests; declare only actual keys above; gate with --allow-g2"
        return ("ALLOW_G2_FROM_ACTUAL_FAILURE" if actual else "STOP_NO_RECORDED_FAILURE"), res
    if primary_supported or attribution: return "G2_PRIMARY_SUPPORTED" if primary_supported else "G2_NO_SUPPORT", res
    res["actual_failure_keys"] = sorted(set().union(*(set(r["failures"]) | set(r["unknown"]) for r in rows.values())))
    res["budget"] = "two generations only; no G3, no duration/gate relaxation, no silent retry"
    return "G2_NO_SUPPORT_STOP", res


FAILURE_RESEARCH = {
 "ground_spark_readout": ("④ 接地摩擦火花的归属、时窗与可读性",
    ["逐接触事件对齐 contacts.csv 的 ticks/世界接触点/速度/切向功与生成帧；检验 G1 文本先验是否在无火反事实中仍造火",
     "比较原始主视与低位见证的 F40/41、F42-46、F47-50、F54-84 火花出现时刻和接地支撑；禁止车轴漂火",
     "G2 必须先做可证伪的算法探针（例如时间-事件条件保真是否被文本先验覆盖），再决定改编码/参考调度，不以增强亮度当结论"],
    "input/effective-condition audit + per-contact aligned frame table (generated vs witness vs physical reference), false-fire examples in nospark"),
 "nospark_control_toggle_not_confirmed": ("反事实开关未在成片中确认分离",
    ["检验无火 nospark 原生视频是否确被编码且 role=reference（核对 hash/conditions/log timeout），排除控制端未生效",
     "对同一位置/时窗做物理有火 vs 无火源视图及两臂输出对照，区分模型先验合成与条件读取"],
    "video-condition effective token/time audit + paired fire evidence at same seed/frame"), 
 "left_door_old_injury_local_preserved": ("② 左门旧伤局部坐标、首次写入后冻结与遮挡诚实性",
    ["逐帧重投影旧伤区域到主视/低位见证，报告可见面积/遮挡比，不以全局相似性替代局部",
     "检查旧伤是否从首撞到后段被抹平、迁移或随门框新载荷一起变化；不可判帧 abstain 并列入证据"],
    "local-coordinate old-injury vertex maps, visibility/occlusion ratios per frame, failure samples"),
 "roof_plastic_residual_persists_after_rebound": ("① 车顶首触屈服、弹性回弹后的不可逆残余",
    ["分开审计弹性g(t)衰减回零与不可逆塑性q_res(t)继续存在；保留tick级别量",
     "检验主视/低位/模型实际采样尺度是否真能分辨残余与回弹；若源视不可证伪，换单变量并记录被筛掉的负例"],
    "physical residual vs elastic witness curves near F47/F50/F84/F95 and generated silhouette/appearance evidence where visible; no physical-curve-as-pass"),
 "inverted_long_slide_present": ("倒扣长滑及 F56–84 支撑连续性",
    ["检查倒扣、车轮/车顶/滑行姿态全程支撑与速度衰减；报告哪一帧开始失稳/复位",
     "对照盲评逐条倒扣长滑失败，不改门槛或延长到4秒以外"],
    "per-frame attitude/support/ground-gap and long-slide failure frames"),
 "roof_contact_timing": ("①/时间轴：车顶首次触地/弹离/再触与参考相位",
    ["对照连续参考的原生帧索引与物理接触阶段 F40/41、F42-46、F47-50、F56-84",
     "查模型实际时间步/参考帧对应和视觉编码是否丢失顺序；提出算法级时域保真实验，禁止靠后期切镜调整"],
    "native reference frame-time binding audit + same-tick generated comparison"),
 "photographic_appearance_preserved": ("摄影感/结构硬门槛回归",
    ["分项定位形变、复制、穿模、摄影风格掉落的帧窗及条件，保持既有硬门槛",
     "反事实不足通过也必须保留，不能只挑成功样本；如确认为取舍，应拒绝升版或多目标阻塞"],
    "appearance failure frame windows, confounds, and protected-gate impact table"),
 "direction_not_clockwise": ("翻滚方向/运动时序被反转或无法判定",
    ["独立用左右尾灯身份/标志跟踪 signed roll；并把反向当作错误而非正向成功",
     "检查参考视频帧顺序在编码、条件打包、去噪分支和采样上的 binding；低置信维持 abstain"],
    "signed lamp identity track + reference-vs-output order/temporal probe"),
 "coordinator_not_pass": ("协调端盲评整体否决", ["按协调端原文逐条归并到更小的可证伪 failure_keys；不得把泛化否决改写成自己宣称通过"],
    "verbatim coordinator blind review, itemized frames/fields, transcript hash"),
}
def auto_research_tasks(gen, rows, dec):
    """Turn actual failure keys into concrete, protected-gate-aware research assignments."""
    dist = {}
    for name, r in rows.items():
        ev = r.get("failure_evidence") or []
        for k in set(r.get("failures", [])) | set(r.get("unknown", [])):
            d = dist.setdefault(k, {"key": k, "count_tasks": 0, "tasks": [], "observed_fail_tasks": 0, "unreadable_or_unknown_tasks": 0, "windows": {}, "blind_reasons": []})
            d["count_tasks"] += 1; d["tasks"].append(name)
            if k in r.get("unknown", []) and k not in r.get("failures", []): d["unreadable_or_unknown_tasks"] += 1
            else: d["observed_fail_tasks"] += 1
            if r.get("blind_reason"): d["blind_reasons"].append(r["blind_reason"])
            for x in ev:
                if isinstance(x, dict) and x.get("key") == k:
                    w = str(x.get("window") or x.get("frames") or "unspecified"); d["windows"][w] = d["windows"].get(w, 0) + 1
    out = []
    for i, (k, d) in enumerate(sorted(dist.items(), key=lambda kv: (-kv[1]["count_tasks"], kv[0])), 1):
        title, probes, evidence = FAILURE_RESEARCH.get(k, ("未别名化的实际盲评失败类别", ["阅读协调端原文并在下一轮前先定义可复核的失败键，不能只写报告"], "verbatim blind evidence and frame-aligned witness"))
        out.append({"id": f"{gen}-R{i:02d}", "target_failure_key": k, "title": title, "failure_count": d["count_tasks"],
                    "observed_fail_tasks": d["observed_fail_tasks"], "unreadable_or_unknown_tasks": d["unreadable_or_unknown_tasks"],
                    "affected_private_tasks": sorted(d["tasks"]), "observed_windows": d["windows"], "blind_reasons": d["blind_reasons"],
                    "protected_gates_all_still_hard": FIELDS, "protected_timing_F": ["40-41 local first touch", "42-46 rebound/gap", "47-50 recontact", "56-84 long inverted slide"],
                    "probe_experiments_required_before_algorithm": probes, "required_evidence": evidence,
                    "acceptance": "target failure must be independently blind readable and all protected hard gates remain pass/high; source-view-only curves never grant generated pass",
                    "budget": "G2 only; no G3, no threshold/window/duration relaxation, no retries for luck"})
    task = {"schema": "g51-auto-research-task/1", "generated_utc": now(), "from_gen": gen, "controller_decision": dec,
            "instruction_to_dsh": "Prioritize the largest observed failure cluster; run its probe experiment; change real inference algorithm/code only if supported, never just coefficients. Record negative controls.",
            "failures": out}
    write_json(Path(__file__).resolve().parents[1] / "controller" / f"next-task-{gen}.json", task)
    nxt = Path(__file__).resolve().parents[1] / "controller/next-task.json"
    if gen == "g1" or not nxt.exists(): write_json(nxt, task)
    return out

class Controller:
    def __init__(self, root=ROOT_DEFAULT, runtime=None):
        self.root = Path(root).resolve(); self.g = self.root / G51_REL
        self.runtime = Path(runtime).resolve() if runtime else self.root / ".runtime/g51"
    def _plan(self, gen):
        pp = self.g / "controller" / f"{gen}-plan.json"; ph = self.g / "controller" / f"{gen}-plan.sha256"
        if not pp.is_file(): return None, {"plan_missing": True}
        plan = read_json(pp); bind = {"plan_sha256_actual": sha_file(pp), "plan_sha256_declared": ph.read_text().strip() if ph.is_file() else None}
        bind["plan_hash_matches"] = bool(ph.is_file() and bind["plan_sha256_actual"] == bind["plan_sha256_declared"])
        ok = bind["plan_hash_matches"] and plan.get("gen") == gen and plan.get("schema") == "g51-plan-v1"
        return plan, {"ok": ok, **bind}
    def plan_check(self, gen):
        plan, b = self._plan(gen)
        if plan is None: return {"gen": gen, "ok": False, **b}
        tasks = plan.get("tasks", []); expected = {(a, s) for a in ARMS for s in SEEDS}; actual = {(t.get("arm"), t.get("seed")) for t in tasks}
        b["all_six_arm_seed_pairs_present"] = expected == actual and len(tasks) == 6
        b["prereg_sha_actual"] = sha_file(self.g / "README.md") if (self.g / "README.md").is_file() else None
        b["prereg_sha_declared"] = plan.get("prereg_sha256_declared")
        b["prereg_hash_matches"] = b["prereg_sha_actual"] == b["prereg_sha_declared"]
        inputs = plan.get("inputs_sha256") or {}; bad = []
        for rel, want in inputs.items():
            if rel == "source_view_metrics.json": continue  # evidence copy; canonical is runtime qa
            p = self.g / "inputs" / rel
            if not p.is_file() or sha_file(p) != want: bad.append(rel)
        b["inputs_hash_bad"] = bad
        b["ok"] = bool(b.get("ok") and b["all_six_arm_seed_pairs_present"] and b["prereg_hash_matches"] and not bad)
        return {"gen": gen, **b}
    def run(self, gen):
        plan, bind = self._plan(gen)
        if plan is None or not bind.get("ok"): raise SystemExit(f"plan binding invalid {gen}: {bind}")
        pc = self.plan_check(gen)
        rp = self.g / "evidence" / gen / "review-table.json"; review = read_json(rp) if rp.is_file() else None
        media_p = self.g / "evidence/media.json"; media = (read_json(media_p) or {}).get("items", {}) if media_p.is_file() else {}
        originals = read_json(self.runtime / "evidence/originals.json") or {}
        blind_p = self.runtime / f"blind-{gen}.json"; blind = read_json(blind_p) or {}
        rows = {}; allf = set(); allu = set()
        for t in plan["tasks"]:
            name = t["name"]; rv = ((review or {}).get("items") or {}).get(name)
            raw = self.runtime / "collect/raw" / f"{name}.mp4"; pub = self.g / "takes" / f"{name}.mp4"; m96 = self.g / "media" / f"{name}-96.mp4"
            ob = originals.get(name, {})
            probe = decode_check(m96)
            bound = media.get(name)
            # media manifest is the 96f delivery; additionally bind raw private public-silent stream.
            extra = {"private_raw_present": raw.is_file(), "public_raw_present": pub.is_file()}
            if raw.is_file() and ob.get("original_private_sha256"): extra["private_raw_hash_ok"] = sha_file(raw) == ob["original_private_sha256"]
            if pub.is_file() and ob.get("public_sha256"): extra["public_raw_hash_ok"] = sha_file(pub) == ob["public_sha256"]
            if pub.is_file() and bound and bound.get("raw_public_silent_sha256"): extra["manifest_raw_binding_ok"] = sha_file(pub) == bound["raw_public_silent_sha256"]
            if any(v is False for v in extra.values()):
                probe = dict(probe); probe["decoded"] = False; probe["error"] = "raw/hash binding mismatch"
            # review under neutral blind ID is mandatory; never infer from filename.
            bid = blind.get(name); extra["blind_id"] = bid; extra["review_had_blind_confidence"] = bool(rv and rv.get("confidence") in CONF_OK)
            if not bid or rv is None or rv.get("verdict") not in ("pass", "fail", "unknown", "abstain"):
                rv = None if rv is None else rv
            row, f, u = classify(t, rv, probe, bound)
            if not bid: f.append("not_blind_mapped")
            row["bindings"].update(extra); row["failures"] = sorted(set(f)); rows[name] = row; allf |= set(f); allu |= set(u)
        # duplicate video integrity across the six new deliveries (no dedup as success)
        hs = {}
        for n, r in rows.items():
            h = r["decode"].get("sha256")
            if h and h in hs:
                rows[n]["failures"].append("duplicate_video"); rows[hs[h]]["failures"].append("duplicate_video"); allf.add("duplicate_video")
            hs[h] = n
        meta = (review or {}).get("decision_context") or {}
        dec, det = decision(gen, rows, plan, meta)
        out = {"schema": "g51-controller-round/1", "generated_utc": now(), "gen": gen, "plan_check": pc,
               "plan_file": str((self.g / "controller" / f"{gen}-plan.json").relative_to(self.root)), **bind,
               "review_table_sha256": sha_file(rp) if rp.is_file() else None,
               "review_source_sha256": (review or {}).get("source_markdown_sha256"),
               "blind_mapping_sha256": sha_file(blind_p) if blind_p.is_file() else None,
               "role": "executable hash/decode/review gate; agent-authored algorithm outside controller; not a visual reviewer",
               "per_task": rows, "failure_keys": sorted(allf), "unknown_keys": sorted(allu),
               "decision": dec if review is not None else "PENDING_COORDINATOR_REVIEW", "decision_detail": det,
               "note": "Visual pass is transcribed only from coordinator blind review. Auto metrics are advisory and absent from gating."}
        out["auto_research_tasks"] = auto_research_tasks(gen, rows, out["decision"])
        write_json(self.g / "evidence" / gen / "controller-round.json", out); write_json(self.g / "controller" / f"{gen}-decision.json", out)
        return out
    def allow_g2(self):
        g1 = read_json(self.g / "controller/g1-decision.json") or {}
        plan, bind = self._plan("g2")
        reasons = []
        if g1.get("decision") != "ALLOW_G2_FROM_ACTUAL_FAILURE": reasons.append("g1 decision does not allow a G2 from actual failure")
        if plan is None or not bind.get("ok"): reasons.append("g2 plan hash/schema invalid")
        if not reasons:
            pc2 = self.plan_check("g2")
            if not pc2.get("ok"): reasons.append("g2 plan/prereg/input hash check failed")
            actual = set(g1.get("decision_detail", {}).get("actual_failure_keys") or g1.get("failure_keys") or [])
            mapped = set(plan.get("hypothesis_failure_keys") or [])
            if not mapped or not mapped <= actual: reasons.append("G2 hypothesis does not map only to actual G1 failure keys")
            if not plan.get("requires_algorithm_change") or not isinstance(plan.get("code_changes"), list) or not plan["code_changes"]:
                reasons.append("no declared algorithm/code change")
            # At least one changed source file must have verified before/after sha and different bytes.
            good_change = False
            for c in plan.get("code_changes") or []:
                a = self.g / c.get("before_path", ""); b = self.g / c.get("after_path", "")
                if a.is_file() and b.is_file() and sha_file(a) == c.get("before_sha256") and sha_file(b) == c.get("after_sha256") and sha_file(a) != sha_file(b):
                    good_change = True; break
            if not good_change: reasons.append("no verified nonempty source hash difference")
            tc = plan.get("test_command"); cc = plan.get("counterexample_command")
            runs = {}
            def runcmd(label, cmd, want_zero):
                if not isinstance(cmd, list) or len(cmd) < 2 or cmd[0] not in ("python3", "sys.executable"):
                    reasons.append(f"{label} command missing/not executable"); return
                scr = (self.g / cmd[1]).resolve()
                if self.g.resolve() not in scr.parents or not scr.is_file():
                    reasons.append(f"{label} test script not under public G51 tree"); return
                argv = [sys.executable, str(scr)] + list(cmd[2:])
                try:
                    r = subprocess.run(argv, cwd=str(self.g), text=True, capture_output=True, timeout=300)
                except Exception as e:
                    reasons.append(f"{label} command failed to launch: {e}"); return
                runs[label] = {"argv_relative": ["python3", cmd[1]] + list(cmd[2:]), "script_sha256": sha_file(scr), "returncode": r.returncode,
                               "expected_zero": want_zero, "stdout": r.stdout[-12000:], "stderr": r.stderr[-12000:], "stdout_sha256": hashlib.sha256(r.stdout.encode()).hexdigest()}
                if want_zero and r.returncode != 0: reasons.append(f"{label} executed test returned {r.returncode} (wanted 0)")
                if (not want_zero) and r.returncode == 0: reasons.append(f"{label} pre-fix counterexample unexpectedly exited 0; not a real failing counterexample")
            if not reasons:
                runcmd("after_fix", tc, True); runcmd("before_fix_counterexample", cc, False)
            if runs and (runs.get("after_fix", {}).get("returncode") != 0 or runs.get("before_fix_counterexample", {}).get("returncode", 0) == 0):
                reasons.append("executed tests do not show passing fix with failing old-behavior counterexample")
            if plan.get("parameter_only") is not False: reasons.append("parameter-only change forbidden")
            if plan.get("g3_authorized") is not False: reasons.append("G3 not authorized")
        out = {"schema": "g51-g2-release-gate/1", "generated_utc": now(), "allowed": not reasons, "reasons": reasons,
               "g1_decision": g1.get("decision"), "g2_plan_sha256": bind.get("plan_sha256_actual"),
               "command_runs": runs if not reasons or "runs" in locals() else {}, "python": sys.version.split()[0],
               "agent_vs_controller": "agent writes algorithm/tests; controller executes the real passing test and expecting-nonzero old-behavior counterexample, hashes scripts/outputs; not visual reviewer"}
        write_json(self.g / "evidence/g2-test-executed.json", out)
        write_json(self.g / "evidence/g2-submit-authorized.json", out)
        return out

def selftest():
    task = lambda arm="rebound", seed=9653171: {"name": f"g1-{arm}-s1", "arm": arm, "seed": seed}
    goodrev = lambda arm="rebound", **kw: {"verdict": "pass", "confidence": "high", "signed_roll_visual": "clockwise", "condition_direction_matches": "pass",
        "fields": {k: "pass" for k in FIELDS}, "ground_spark_readout": "pass" if arm == "rebound" else "absent_expected", "failure_keys": [], **kw}
    probe = {"decoded": True, "readable_frames": 96, "fps_cv": 24.0, "sha256": "a"}; bound = {"media_sha256": "a"}
    # 1 Reversed action must never pass as forward, even with glowing appearance and all other fields pass.
    r = goodrev(reversed=True); r["signed_roll_visual"] = "counterclockwise"
    row, f, u = classify(task(), r, probe, bound); assert "direction_not_clockwise" in f
    # 2 Unknown/low/abstain is rejection, never silently true.
    for key in ("confidence",):
        r = goodrev(); r[key] = "low"; _, f, _ = classify(task(), r, probe, bound); assert "low_or_uncertain_confidence" in f
    r = goodrev(); r["fields"]["roof_contact_timing"] = "unknown"; _, f, u = classify(task(), r, probe, bound); assert "roof_contact_timing" in u
    _, f, _ = classify(task(), {"verdict": "abstain", "confidence": "low"}, probe, bound); assert "coordinator_not_pass" in f
    # 3 A reversed-looking reference direction is not evidence for us: our forward arm requires clockwise.
    # 4 No-spark control showing visible sparks does not count as confirmed toggle.
    _, f, _ = classify(task("nospark"), goodrev("nospark", ground_spark_readout="pass"), probe, bound); assert "nospark_control_toggle_not_confirmed" in f
    # 4b Original acceptance hard vetoes: the three added omitted fields must reject fail AND unknown/missing.
    for hk in ("left_door_old_injury_local_preserved", "roof_plastic_residual_persists_after_rebound", "inverted_long_slide_present"):
        r = goodrev(); r["fields"][hk] = "unknown"; _, f, u = classify(task(), r, probe, bound); assert hk in u and not f, (hk, f, u)
        r = goodrev(); r["fields"][hk] = "fail"; _, f, u = classify(task(), r, probe, bound); assert hk in f, (hk, f)
        r = goodrev(); r["fields"].pop(hk); _, f, u = classify(task(), r, probe, bound); assert hk in u, (hk, f, u)
    # 5 Hash mismatch, duplicate, missing blind map/review block release.
    _, f, _ = classify(task(), goodrev(), dict(probe, sha256="b"), bound); assert "media_hash_mismatch" in f
    _, f, _ = classify(task(), None, probe, bound); assert "missing_review" in f
    rows = {f"x{i}": {"failures": ["missing_review"], "unknown": []} for i in range(2)}
    # duplicate check lives in Controller.run; pure decision on incomplete rows must not release.
    dec, det = decision("g1", {"r": {"seed": 9653171, "arm": "rebound", "failures": [], "unknown": [], "verdict": "pass"}}, {}, {})
    assert dec != "RELEASE_G1_SUPPORTED"
    # 6 G2 needs real mapped failure; empty mapping / replay must not release.
    # (allow_g2 checks hash-bound plan + source diff + test evidence; an empty hypothesis fails subset test.)
    print("G51 controller selftest PASS: paired reversed-direction trap rejected; low/unknown/abstain rejected; left-door old injury, roof residual and inverted long slide missing/fail/unknown each veto; missing review/hash mismatch blocked; unconfirmed no-spark control blocked; partial cohort never releases.")
    return 0

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--selftest", action="store_true"); ap.add_argument("--root", type=Path, default=ROOT_DEFAULT)
    ap.add_argument("--plan-check", choices=["g1", "g2"]); ap.add_argument("--gen", choices=["g1", "g2"]); ap.add_argument("--allow-g2", action="store_true")
    a = ap.parse_args(); c = Controller(a.root)
    if a.selftest: return selftest()
    if a.plan_check: print(json.dumps(c.plan_check(a.plan_check), indent=2)); return 0
    if a.gen:
        o = c.run(a.gen); print(json.dumps({"gen": a.gen, "decision": o["decision"], "failure_keys": o["failure_keys"], "unknown_keys": o["unknown_keys"], "round_sha256": sha_file(c.g / "evidence" / a.gen / "controller-round.json")}, indent=2)); return 0
    if a.allow_g2:
        o = c.allow_g2(); print(json.dumps(o, indent=2)); return 0 if o["allowed"] else 2
    ap.print_help(); return 0
if __name__ == "__main__":
    sys.exit(main())
