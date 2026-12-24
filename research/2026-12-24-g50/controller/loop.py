#!/usr/bin/env python3
"""G50 reproducible round evaluator / next-decision controller (not a G2 author).

Reuses the G49 controller's operating ideas (frozen plan, hash-bound blind review,
explicit failure keys, pending hypothesis vs supported claim) but is honest about
provenance: this G50 script was written AFTER G2 results, to replay both rounds from
real artifacts. It did not choose G2's algorithm and does not relabel the agent's
mid-G1 G2 proposal as controller-generated. There is no transport/submission here:
all takes already ran; duplicate submission is impossible by construction.

For each take in controller/{g1,g2}-plan.json it:
  1. decodes the 96f delivery with OpenCV and checks 96 frames at 24 fps;
  2. hashes the delivery and checks evidence/media.json; when the private runtime is
     present, also checks original take vs public silent stream and 384f slow motion;
  3. reads program-assisted roll JSON from evidence/{gen}/auto-roll; never promotes
     it to reviewer verdict (missing/uncertain remains unknown);
  4. reads executor-transcribed coordinator blind review from evidence/{gen}/review-table.json
     (source markdown + hash are recorded) and classifies hard failures semantically:
     unknown/low confidence are rejection reasons, not passes; reversed physical
     direction mismatch is expected, but reversed timing/appearance still apply;
     zero is a confound screen, never counted as a controlled success;
  5. derives per-seed pairing, integrity checks and one explicit next decision.
No network, credentials, prompts or other sessions are read. Exit 0 if controller ran.

Usage (from project root):
  python3 research/2026-12-24-g50/controller/loop.py --gen g1
  python3 research/2026-12-24-g50/controller/loop.py --gen g2
  python3 research/2026-12-24-g50/controller/loop.py --selftest   # counterexamples
The shell wrapper controller/status.sh shows the one-command status/decision.
"""
from __future__ import annotations
import argparse, hashlib, json, math, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT_DEFAULT = Path(__file__).resolve().parents[3]
G50_REL = Path("research/2026-12-24-g50")
SEEDS = [9653171, 9653172, 9653173]
ARMS = ["correct", "reversed", "zero"]
STRUCT = ["single_vehicle_single_vault", "single_handwheel", "roof_contact_timing"]
APPEARANCE = "photographic_appearance_preserved"
DIRECTION = "condition_direction_matches"
FIELDS = ["single_vehicle_single_vault", "single_handwheel", "roll_direction_matches_geometry", "roof_contact_timing"]
CONF_OK = {"high", "medium"}
# Failure classes that the single allowed G1->G2 revision addressed. Mechanically
# checked against the coordinator's G1 table, not invented here.
G2_HYPOTHESIS_CLASSES = {"roof_contact_timing", "photographic_appearance_preserved"}
# Failures that end the programme regardless of remaining budget.
FATAL_INTEGRITY = {"decode_failed", "media_hash_mismatch", "plan_incomplete", "missing_review", "duplicate_video_across_arms"}


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def sha_obj(o) -> str:
    return hashlib.sha256(json.dumps(o, sort_keys=True, ensure_ascii=False,
                                      separators=(",", ":")).encode()).hexdigest()


def read_json(p: Path):
    return json.loads(p.read_text())


def write_json(p: Path, o) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(o, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(p)


def probe_media(path: Path) -> dict:
    """Real decode, not container metadata trust: count readable frames and inspect them."""
    try:
        import cv2
    except Exception as e:  # dependency is listed in requirements; fail explicit
        return {"decoded": False, "error": f"opencv unavailable: {e}"}
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        return {"decoded": False, "error": "VideoCapture not opened"}
    frames = 0
    width = height = None
    while True:
        ok, im = cap.read()
        if not ok:
            break
        frames += 1
        if im is not None:
            height, width = im.shape[:2]
    cap.release()
    return {"decoded": frames > 0, "readable_frames": frames, "width": width, "height": height,
            "fps_declared": None, "sha256": sha_file(path)}


def classify_task(task: dict, review: dict | None, auto: dict | None, media: dict | None,
                  originals: dict | None, runtime: Path | None, media_dir: Path, media_probe: dict | None = None) -> tuple[dict, list]:
    """Pure-ish per-take classification. Returns (row, failure_keys)."""
    name, arm = task["name"], task["arm"]
    files = []
    fail = []
    name_media = media_dir / f"{name}-96.mp4"
    m = dict(media_probe) if media_probe is not None else (probe_media(name_media) if name_media.is_file() else {"decoded": False, "error": "missing"})
    media_ok = bool(m.get("decoded") and m.get("readable_frames") == 96 and m.get("fps", 24) == 24)
    # fps is checked from the frozen manifest and, if ffprobe exists, r_frame_rate is validated by prepare_media.
    if media_probe is None:
        try:
            import cv2
            cap = cv2.VideoCapture(str(name_media)); fps = cap.get(cv2.CAP_PROP_FPS); cap.release()
            m["fps_cv"] = round(float(fps), 3); m["fps"] = int(round(float(fps)))
            m["duration_s"] = round(m.get("readable_frames", 0) / float(fps), 4) if fps else None
        except Exception as e:
            m["error"] = f"fps check: {e}"
    if not m.get("decoded"):
        fail.append("decode_failed")
    elif m.get("readable_frames") != 96 or abs((m.get("fps_cv") or 0) - 24.0) > 0.01:
        fail.append("decode_failed")
    if media and m.get("decoded") and m.get("sha256") != media.get("media_sha256"):
        fail.append("media_hash_mismatch")
    binds = {}
    if originals and runtime:
        ob = originals.get(name, {})
        raw = runtime / "collect/raw" / f"{name}.mp4"
        relpub = ob.get("public_silent") or f"takes/{name}.mp4"
        pub = runtime.parents[1] / G50_REL / relpub
        slow = media_dir / f"{name}-slow4x.mp4"
        binds["private_original_present"] = raw.is_file()
        if raw.is_file():
            binds["private_original_sha_matches"] = sha_file(raw) == ob.get("original_private_sha256")
            if not binds["private_original_sha_matches"]:
                fail.append("media_hash_mismatch")
        if pub.is_file():
            binds["raw_silent_sha_matches"] = sha_file(pub) == ob.get("public_sha256")
            if not binds["raw_silent_sha_matches"]:
                fail.append("media_hash_mismatch")
        if slow.is_file():
            binds["slow4x_sha_matches"] = sha_file(slow) == media.get("slow4x_sha256")
            if not binds["slow4x_sha_matches"]:
                fail.append("media_hash_mismatch")
    auto_d = {"available": bool(auto), "direction": None, "confidence": None, "coverage": None,
              "signed_delta_deg": None, "advisory_only": True}
    if auto:
        rd = auto.get("roll_direction", {})
        auto_d.update(direction=rd.get("label"), confidence=rd.get("confidence"),
                      coverage=rd.get("coverage"), signed_delta_deg=rd.get("signed_delta_deg"))
    row = {"task": name, "arm": arm, "seed": task["seed"], "decode": m, "bindings": binds,
           "auto_roll_advisory": auto_d}
    if review is None:
        fail.append("missing_review")
        row.update(director_verdict=None, reviewer=None, failures=sorted(set(fail)), unknown=[])
        return row, fail
    # Reviewer/table values are transcribed from coordinator output; no inference from filenames.
    rv = review
    conf = rv.get("confidence")
    signed = rv.get("signed_roll_visual")
    fields = rv.get("fields") or {}
    unknown_ref = rv.get("director_reference")
    failures = list(fail)
    unknowns = []
    if rv.get("verdict") != "pass":
        failures.append("coordinator_not_pass")
    for fld in fields:
        if fields[fld] == "fail":
            failures.append(fld)
        elif fields[fld] != "pass":
            unknowns.append(fld)
    if conf not in CONF_OK:
        failures.append("low_or_uncertain_confidence")
    if rv.get("condition_direction_matches") not in ("pass", "not_applicable"):
        failures.append("condition_direction_matches")
    if rv.get("photographic_appearance_preserved") != "pass":
        failures.append(APPEARANCE)
    if rv.get("late_orange_candidate") is True:
        failures.append("late_orange_candidate")
    # Direction check from decoded reviewer observation; controller does not overwrite reviewer/auto disagreement.
    if arm == "correct":
        if signed != "clockwise": failures.append("direction_not_clockwise")
    elif arm == "reversed":
        if signed != "counterclockwise": failures.append("direction_not_counterclockwise")
        # The generic G48 geometry-direction field is expected to fail for a counterfactual;
        # it is recorded but not counted as a physical acceptance failure.
        failures = [f for f in failures if f != "roll_direction_matches_geometry"]
    elif arm == "zero":
        pass  # confound screen; zero is not credited as controlled success
    # Explicit reviewer failure codes (e.g. multi_handwheel, camera_cut) supplement fields.
    failures += list(rv.get("failure_keys", []))
    if arm in ("correct", "reversed"):
        # Hard gates: every coordinator field must be present and pass unless explicitly N/A only for reversed direction geometry.
        for fld in FIELDS:
            if rv.get(arm == "reversed" and fld == "roll_direction_matches_geometry"):
                continue
            if fields.get(fld) != "pass":
                # unknown already recorded; absent is also not a pass
                if fields.get(fld) not in ("fail", "unknown"):
                    unknowns.append(fld)
    if arm == "correct" and rv.get("condition_direction_matches") != "pass":
        unknowns.append(DIRECTION)
    # Reversed: signed CCW is its condition check; generic field only needed if reviewer supplied.
    row.update(director_verdict=rv.get("verdict"), confidence=conf, signed_roll_visual=signed,
               condition_direction_matches=rv.get("condition_direction_matches"),
               fields=fields, photographic_appearance_preserved=rv.get("photographic_appearance_preserved"),
               late_orange_candidate=rv.get("late_orange_candidate"),
               director_reason=rv.get("reason"), director_reference=unknown_ref,
               failures=sorted(set(failures)), unknown=sorted(set(unknowns)))
    return row, sorted(set(failures))


def next_decision(gen: str, rows: dict, plan: dict, review_meta: dict) -> tuple[str, dict]:
    """Mechanical next decision. No success is invented; no further generation is auto-authored."""
    any_integrity = any(set(r["failures"] + r["unknown"]) & FATAL_INTEGRITY for r in rows.values())
    if any_integrity:
        return "STOP_INTEGRITY", {"reason": "decode/hash/plan/review binding incomplete or duplicate"}
    per_seed = {}
    all_pass = True
    for seed in SEEDS:
        c = next((r for r in rows.values() if r["seed"] == seed and r["arm"] == "correct"), None)
        rv = next((r for r in rows.values() if r["seed"] == seed and r["arm"] == "reversed"), None)
        z = next((r for r in rows.values() if r["seed"] == seed and r["arm"] == "zero"), None)
        cp = bool(c and c["director_verdict"] == "pass" and not c["failures"] and not c["unknown"])
        rp = bool(rv and rv["director_verdict"] == "pass" and not rv["failures"] and not rv["unknown"])
        # zero must be decoded and must not show same controlled behaviour; retained as coordinator screen.
        zs = (z or {}).get("director_verdict")
        per_seed[str(seed)] = {"correct_pass": cp, "reversed_diagnostic_pass": rp, "zero_director": zs,
                               "both_active_pass": cp and rp}
        if not (cp and rp):
            all_pass = False
    # Zero confound: principal investigator's frozen rule says any difference-with-zero failure is not YES.
    zero_confound = bool(review_meta.get("zero_confound") or review_meta.get("control_claim_not_established"))
    supported = all_pass and not zero_confound
    result = {"per_seed": per_seed, "all_three_pairs_hard_pass": all_pass,
              "zero_confound_or_support_denied_by_reviewer": zero_confound,
              "control_claim_supported": supported}
    if supported:
        return "RELEASE_CONTROL_SUPPORTED", result
    if gen == "g1":
        actual = set().union(*(list(r["failures"]) + list(r["unknown"]) for r in rows.values()))
        covered = sorted((actual & G2_HYPOTHESIS_CLASSES))
        if covered:
            result["hypothesis_failure_classes_matched"] = covered
            result["policy"] = "ALLOW_ONE_REVALIDATION_ONLY: frozen G2 native-video ref proposed by agent from observed G1 failures; same hard gates, no promotion."
            return "ALLOW_ONE_REVALIDATION", result
        return "STOP_NO_MAPPABLE_HYPOTHESIS", result
    # g2 is final by assignment: two generations only. Never propose G3 or relaxed gates.
    result["budget"] = "two generations prescribed; both executed; no G3 authorized by assignment"
    return "STOP_TWO_GENERATION_SCOPE_EXHAUSTED", result


class G50:
    def __init__(self, root: Path = ROOT_DEFAULT, runtime: Path | None = None):
        self.root = Path(root).resolve(); self.g50 = self.root / G50_REL
        self.runtime = Path(runtime).resolve() if runtime else self.root / ".runtime/g50"

    def run(self, gen: str, write: bool = True) -> dict:
        plan_path = self.g50 / "controller" / f"{gen}-plan.json"
        plan = read_json(plan_path)
        tasks = plan.get("tasks", [])
        review_path = self.g50 / "evidence" / gen / "review-table.json"
        review = read_json(review_path) if review_path.is_file() else {"items": {}, "source": "MISSING"}
        media = read_json(self.g50 / "evidence/media.json")["items"]
        originals_path = self.runtime / "evidence/originals.json"
        originals = read_json(originals_path) if originals_path.is_file() else None
        auto_dir = self.g50 / "evidence" / gen / "auto-roll"
        rows = {}; all_fail = set(); all_unknown = set()
        # plan completeness first
        expected = {(a, s) for a in ARMS for s in SEEDS}
        actual = {(t.get("arm"), t.get("seed")) for t in tasks}
        if expected != actual or len(tasks) != 9:
            all_fail.add("plan_incomplete")
        for t in tasks:
            name = t["name"]; ap = auto_dir / f"{name}.roll.json"
            auto = read_json(ap) if ap.is_file() else None
            rv = (review.get("items") or {}).get(name)
            row, fk = classify_task(t, rv, auto, media.get(name), originals, self.runtime, self.g50 / "media")
            rows[name] = row; all_fail.update(fk); all_unknown.update(k for k in fk if k.startswith("low_") or k in STRUCT or k in FIELDS)
        # duplicate video across arms/seeds is integrity failure (all-zero identical static raw is also flagged; zero expected to differ)
        hs = {}
        for name, r in rows.items():
            h = r["decode"].get("sha256")
            if h and h in hs:
                rows[name]["failures"].append("duplicate_video_across_arms"); rows[hs[h]]["failures"].append("duplicate_video_across_arms")
                all_fail.add("duplicate_video_across_arms")
            hs[h] = name
        decision, extra = next_decision(gen, rows, plan, review.get("decision_context") or {})
        review_meta = dict(review.get("reviewer") or {}) if isinstance(review.get("reviewer"), dict) else {"type": review.get("reviewer"), "provenance": review.get("provenance")}
        out = {"schema": "g50-controller-round/1", "generated_utc": now(), "gen": gen,
               "role": "post_hoc_replayable_evaluator_next_decision_not_g2_author",
               "plan_file": str(plan_path.relative_to(self.root)), "plan_sha256_file": sha_file(plan_path),
               "plan_sha256_declared": plan.get("plan_sha256"),
               "algorithm": plan.get("algorithm"), "review_table": str(review_path.relative_to(self.root)),
               "review_table_sha256": sha_file(review_path) if review_path.is_file() else None,
               "review_provenance": review_meta,
               "seeds": SEEDS, "per_task": rows,
               "failure_keys": sorted(all_fail), "unknown_keys": sorted(all_unknown),
               "decision": decision, "decision_detail": extra,
               "stop_or_allow_is_executed_decision_not_success": True,
               "note": "Coordinator blind review is authoritative for visual gates; automatic lamp tracking is advisory and never promoted. This script was authored after G2 to satisfy replay/decision reproducibility; it did not generate G2's algorithm."}
        if write:
            op = self.g50 / "evidence" / gen / "controller-round.json"
            write_json(op, out)
            dp = self.g50 / "controller" / f"{gen}-decision.json"; write_json(dp, out)
            print(json.dumps({"gen": gen, "decision": decision, "failure_keys": out["failure_keys"],
                              "per_seed": extra.get("per_seed"), "round_sha256": sha_file(op)}, indent=2, ensure_ascii=False))
        return out


def selftest() -> int:
    """Small counterexamples: reversed is not forward; unknown/low never pass; hash/dup/integrity stop; no G3."""
    def task(arm, seed=SEEDS[0], name=None): return {"name": name or f"g2-{arm}-s1", "arm": arm, "seed": seed}
    good = lambda verdict="pass", **kw: {"verdict": verdict, "confidence": "high", "signed_roll_visual": "clockwise",
        "condition_direction_matches": "pass", "photographic_appearance_preserved": "pass", "late_orange_candidate": False,
        "fields": {k: "pass" for k in FIELDS}, "failure_keys": [], **kw}
    m = {"decoded": True, "readable_frames": 96, "fps": 24, "fps_cv": 24.0, "sha256": "a"}; mi = {"media_sha256": "a"}
    # 1 reversed-looking action must not pass as forward
    r = good(signed_roll_visual="counterclockwise"); a = {"roll_direction": {"label": "counterclockwise"}}
    row, fk = classify_task(task("correct"), r, a, mi, None, None, Path("/nonexistent"), media_probe=m)
    assert "direction_not_clockwise" in fk and "roll_direction_matches_geometry" not in fk
    # 2 low confidence/unknown is rejection, not silently true
    r = good(confidence="low"); row, fk = classify_task(task("correct"), r, None, mi, None, None, Path("/nonexistent"), media_probe=m); assert "low_or_uncertain_confidence" in fk
    r = good(); r["fields"]["roof_contact_timing"] = "unknown"; row, fk = classify_task(task("correct"), r, None, mi, None, None, Path("/nonexistent"), media_probe=m); assert "roof_contact_timing" in row["unknown"]
    # 3 hash mismatch -> integrity stop; missing review -> stop; duplicate -> stop
    r = good(); row, fk = classify_task(task("correct"), r, None, {"media_sha256": "b"}, None, None, Path("/nonexistent"), media_probe=m); assert "media_hash_mismatch" in fk
    row, fk = classify_task(task("correct"), None, None, mi, None, None, Path("/nonexistent"), media_probe=m); assert "missing_review" in fk
    rows = {}
    for arm in ARMS:
        rows[arm] = {"seed": SEEDS[0], "arm": arm, "director_verdict": "pass" if arm != "zero" else "fail", "failures": [], "unknown": []}
    assert next_decision("g2", rows, {}, {})[0] == "STOP_TWO_GENERATION_SCOPE_EXHAUSTED"
    # 4 zero confound denies claim even if both active passed
    d, extra = next_decision("g2", rows, {}, {"zero_confound": True}); assert d == "STOP_TWO_GENERATION_SCOPE_EXHAUSTED" and extra["control_claim_supported"] is False
    # 5 G1 failure with timing+appearance permits only one named-policy revalidation
    rows = {k: {"seed": SEEDS[0], "arm": k, "director_verdict": "fail", "failures": ["roof_contact_timing", "photographic_appearance_preserved"], "unknown": []} for k in ARMS}
    d, extra = next_decision("g1", rows, {}, {}); assert d == "ALLOW_ONE_REVALIDATION" and "hypothesis_failure_classes_matched" in extra
    # 6 reversed physical geometry mismatch alone is expected; reversed CCW passes diagnostics, but late orange still fails
    rows2 = {}
    for arm in ("correct", "reversed"):
        r = good(signed_roll_visual="clockwise" if arm == "correct" else "counterclockwise")
        if arm == "reversed": r["fields"]["roll_direction_matches_geometry"] = "fail"
        row, fk = classify_task(task(arm), r, None, mi, None, None, Path("/nonexistent"), media_probe=m); rows2[arm] = {"seed": SEEDS[0], "arm": arm, "director_verdict": "pass", "failures": row["failures"], "unknown": row["unknown"]}
    assert not rows2["reversed"]["failures"] and not rows2["reversed"]["unknown"]
    r = good(signed_roll_visual="counterclockwise", late_orange_candidate=True); row, fk = classify_task(task("reversed"), r, None, mi, None, None, Path("/nonexistent"), media_probe=m); assert "late_orange_candidate" in fk
    print("selftest ok: 6 counterexample groups passed")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gen", choices=["g1", "g2"]); ap.add_argument("--root", default=str(ROOT_DEFAULT)); ap.add_argument("--runtime", default=None); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest: return selftest()
    if not a.gen: ap.error("--gen or --selftest required")
    c = G50(Path(a.root), Path(a.runtime) if a.runtime else None); o = c.run(a.gen); return 0

if __name__ == "__main__":
    raise SystemExit(main())
