#!/usr/bin/env python3
"""G47 research loop: evidence-bound adjudication and evidence-driven policy revision.

Design constraints:
  * An observation cannot promote a round by typing booleans. Every non-automatic
    gate must come from a review artifact whose declared three video hashes match
    the actual files. Machine gates come from probe.py output bound by hash.
  * Strict bool only. Strings, numbers, null and missing keys are rejected or
    treated as unknown (never True).
  * The acceptance gates are the standing criteria and are not relaxed here.
  * All seeds must pass every gate; aggregate scores never hide one seed.
  * The next hypothesis is derived from the actual failed gate names and the
    current policy revision; record() revises the policy when evidence demands it.
"""
import argparse, copy, hashlib, json, os, sys
from pathlib import Path
from gate import classify

HERE = Path(__file__).resolve().parent
IDENT = HERE.parent
ROOT = IDENT.parents[1]
SEEDS = {3: 9653171, 4: 9653172, 5: 9653173}
PROXY_GAIN_RETIRE_PX = 5.0  # policy-only research threshold: retire a mechanism that buys large MAE proximity but fails visual review; never an acceptance gate
EQUIVALENCE_MAX_GAIN_DIFF_PX = 0.25  # same failed gates + per-seed gains within this = equivalent failure, not a new research signal
STRATEGY_TRIGGER = "research-strategy"
GATES = ["frames_96", "identity_unique_car_vault", "vault_handwheel_unique",
         "flip_direction_and_roof_chassis_visibility_correct", "timing_within_tolerance",
         "no_unsourced_glow", "beats_zero_update_ablation"]
AUTO = {"frames_96", "beats_zero_update_ablation", "no_unsourced_glow"}
REVIEW_ROLES = {"agent", "coordinator", "human"}

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()

class EvidenceError(ValueError):
    pass

def strict_bool(v, where):
    if type(v) is not bool:
        raise EvidenceError(f"{where} must be a JSON boolean, got {type(v).__name__}: {v!r}")
    return v

def paths(base=None):
    base = Path(base) if base else HERE
    return {"base": base, "state": base / "state.json", "policy": base / "policy.json"}

def load(base=None):
    p = paths(base)
    state = json.loads(p["state"].read_text()) if p["state"].exists() else {"rounds": {}, "policy_version": 1}
    policy = json.loads(p["policy"].read_text())
    return state, policy

def save(state, policy, base=None):
    p = paths(base); p["base"].mkdir(parents=True, exist_ok=True)
    p["state"].write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n")
    p["policy"].write_text(json.dumps(policy, indent=2, ensure_ascii=False) + "\n")

def _file_matches(rel, declared):
    f = ROOT / rel if not Path(rel).is_absolute() else Path(rel)
    if not f.is_file(): raise EvidenceError(f"missing evidence file: {rel}")
    got = sha(f)
    if got != declared: raise EvidenceError(f"sha256 mismatch for {rel}: declared {declared}, actual {got}")
    return f

def _validate_reviews(obs, video_shas):
    merged = {str(k): {} for k in SEEDS}
    refs = []
    reviews = obs.get("reviews", [])
    if not isinstance(reviews, list): raise EvidenceError("reviews must be a list")
    for r in reviews:
        if not isinstance(r, dict) or "path" not in r or "sha256" not in r: raise EvidenceError("each review needs path+sha256")
        f = _file_matches(r["path"], r["sha256"]); j = json.loads(f.read_text())
        if j.get("role") not in REVIEW_ROLES: raise EvidenceError(f"review role invalid: {j.get('role')}")
        if j.get("videos_sha256") != video_shas: raise EvidenceError(f"review {r['path']} is not bound to these exact three videos")
        ps = j.get("per_seed")
        if not isinstance(ps, dict): raise EvidenceError("review.per_seed missing")
        for sfx in SEEDS:
            flags = ps.get(str(sfx), {})
            if not isinstance(flags, dict): raise EvidenceError("per_seed flags must be an object")
            for g, v in flags.items():
                if g not in GATES: raise EvidenceError(f"unknown gate in review: {g}")
                strict_bool(v, f"review {r['path']} seed {sfx} gate {g}")
                # any explicit false is sticky; a later reviewer cannot launder it to true without being a separate registered review run
                prev = merged[str(sfx)].get(g)
                merged[str(sfx)][g] = (v if prev is None else (prev and v))
        refs.append({"path": r["path"], "sha256": r["sha256"], "reviewer": j.get("reviewer"), "role": j.get("role"), "reviewed_at": j.get("reviewed_at")})
    return merged, refs

def adjudicate(obs, policy, base=None):
    """Validate observation and compute per-seed gates. Never mutates policy/state."""
    if not isinstance(obs, dict): raise EvidenceError("observation must be an object")
    rnd = obs.get("round"); kind = obs.get("kind")
    if not isinstance(rnd, str) or not rnd: raise EvidenceError("round missing")
    if kind not in ("mechanism", "strength_ablation", "zero_update_control"): raise EvidenceError("kind invalid")
    videos = obs.get("videos"); probe_ref = obs.get("probe"); gate_ref = obs.get("code_gate")
    if not isinstance(videos, list) or len(videos) != 3: raise EvidenceError("exactly three videos required")
    bys = {str(v.get("suffix")): v for v in videos if isinstance(v, dict)}
    if set(bys) != {"3", "4", "5"}: raise EvidenceError("videos must cover suffixes 3,4,5")
    video_shas, video_check = [], {}
    for sfx in ("3", "4", "5"):
        v = bys[sfx]
        if v.get("seed") != SEEDS[int(sfx)]: raise EvidenceError("seed mismatch for suffix " + sfx)
        if not isinstance(v.get("path"), str) or not isinstance(v.get("sha256"), str): raise EvidenceError("video path+sha256 required")
        f = _file_matches(v["path"], v["sha256"]); video_shas.append(v["sha256"])
        video_check[sfx] = {"path": v["path"], "sha256": v["sha256"], "bytes": f.stat().st_size, "seed": v["seed"]}
    if not isinstance(probe_ref, dict) or not probe_ref.get("path") or not probe_ref.get("sha256"): raise EvidenceError("probe output path+sha256 required")
    pf = _file_matches(probe_ref["path"], probe_ref["sha256"]); pr = json.loads(pf.read_text())
    if pr.get("round") != rnd: raise EvidenceError("probe round mismatch")
    pv = pr.get("videos")
    if not isinstance(pv, list) or len(pv) != 3: raise EvidenceError("incomplete probe video list: exactly three decoded entries required")
    pmap = {}
    for v in pv:
        if not isinstance(v, dict): raise EvidenceError("probe video entry malformed")
        sfx = str(v.get("suffix"))
        if sfx in pmap: raise EvidenceError("duplicate suffix in probe video list")
        pmap[sfx] = v
    if set(pmap) != {"3", "4", "5"}: raise EvidenceError("probe video list must cover suffixes 3,4,5 for every seed")
    for sfx in ("3", "4", "5"):
        v = pmap[sfx]
        if v.get("seed") != SEEDS[int(sfx)]: raise EvidenceError(f"probe seed mismatch for suffix {sfx}: {v.get('seed')} != {SEEDS[int(sfx)]}")
        if v.get("sha256") != bys[sfx]["sha256"]: raise EvidenceError("probe is not bound to the same videos as observation")
    if set(pr.get("measurements", {})) != {"3", "4", "5"}: raise EvidenceError("probe measurements incomplete")
    if not isinstance(pr.get("reference", {}).get("path"), str) or Path(pr["reference"]["path"]).is_absolute(): raise EvidenceError("probe reference path must be repository-relative")
    # code gate
    code = {"required_for_mechanism": True, "passed": False, "verdict": None, "evidence": None}
    if gate_ref is not None:
        if not isinstance(gate_ref, dict) or not gate_ref.get("path") or not gate_ref.get("sha256"): raise EvidenceError("code_gate needs path+sha256")
        gf = _file_matches(gate_ref["path"], gate_ref["sha256"]); gj = json.loads(gf.read_text())
        code.update({"passed": gj.get("verdict") == "PASS_MECHANISM_DIFF", "verdict": gj.get("verdict"), "evidence": gate_ref["path"],
                     "parent_sha256": gj.get("parent_sha256"), "candidate_sha256": gj.get("candidate_sha256")})
        if obs.get("constraint_sha256") != gj.get("candidate_sha256"): raise EvidenceError("observation constraint sha does not match gate candidate")
        if obs.get("constraint_path"): _file_matches(obs["constraint_path"], obs["constraint_sha256"])
    if kind == "mechanism":
        if not obs.get("constraint_path") or not obs.get("constraint_sha256"):
            raise EvidenceError("mechanism observation requires the real code artifact (constraint_path + constraint_sha256)")
        cf = _file_matches(obs["constraint_path"], obs["constraint_sha256"])
        if not isinstance(cf, Path): raise EvidenceError("code artifact not a file")
        if gate_ref is None: code["passed"] = False
        elif code["candidate_sha256"] != obs["constraint_sha256"]: raise EvidenceError("code artifact sha does not match gate candidate")
    elif obs.get("constraint_path"):
        _file_matches(obs["constraint_path"], obs["constraint_sha256"])
    merged, refs = _validate_reviews(obs, video_shas)
    per_seed = {}
    for sfx in ("3", "4", "5"):
        m = pr["measurements"][sfx]
        vals = {}
        # frames gate: strictly this seed's own probe record; never another seed's frame count
        rec = pmap[sfx]
        vals["frames_96"] = bool(m.get("decoded_frames") == 96 and rec.get("decoded") is True and rec.get("frames") == 96 and rec.get("decoded_frames") == 96)
        # no_unsourced_glow: an explicit review veto is sticky and cannot be overridden by a low orange count
        orange = m.get("late_orange_max_px")
        auto_ok = isinstance(orange, (int, float)) and orange < policy["orange_flag_px"]
        rv = merged[sfx].get("no_unsourced_glow")
        if rv is False: vals["no_unsourced_glow"] = False
        elif auto_ok: vals["no_unsourced_glow"] = True
        else: vals["no_unsourced_glow"] = (rv is True)
        # control gate auto from measured gain, per seed, min margin
        gain = m.get("gain_vs_bare_px")
        vals["beats_zero_update_ablation"] = bool(isinstance(gain, (int, float)) and gain >= policy["min_gain_px"])
        for g in ("identity_unique_car_vault", "vault_handwheel_unique", "flip_direction_and_roof_chassis_visibility_correct", "timing_within_tolerance"):
            vals[g] = merged[sfx].get(g)
        unknown = [g for g in GATES if vals[g] is None]
        for g in unknown: vals[g] = False
        per_seed[sfx] = {"gates": {g: bool(vals[g]) for g in GATES}, "unknown_or_missing_review": unknown,
                         "measurements": m}
    failed = [g for g in GATES if not all(per_seed[s]["gates"][g] for s in per_seed)]
    unverified = []
    if code["verdict"] is None: unverified.append("code_gate_missing")
    elif not code["passed"]: unverified.append("code_gate_not_mechanism_pass")
    for s in per_seed:
        for g in per_seed[s]["unknown_or_missing_review"]:
            if g not in unverified: unverified.append(g + ":seed" + s)
    eligible = kind == "mechanism" and code["passed"] and not failed
    if kind in ("strength_ablation", "zero_update_control"):
        verdict = "ABLATION_ONLY_NOT_FOR_PROMOTION"
    elif not eligible: verdict = "REJECTED"
    else: verdict = "ACCEPTED"
    return {"round": rnd, "kind": kind, "verdict": verdict, "failed_gates": [g for g in GATES if g in failed],
            "per_seed": per_seed, "all_seed_AND": {g: all(per_seed[s]["gates"][g] for s in per_seed) for g in GATES},
            "code_gate": code, "video_check": video_check, "probe": probe_ref, "reviews": refs,
            "constraint_path": obs.get("constraint_path"), "constraint_sha256": obs.get("constraint_sha256"),
            "unverified": unverified, "policy_version_at_adjudication": policy["version"],
            "decision_principal": "automatic evidence validation + registered reviews; promotion never relies on an aggregate score"}

def _equivalent_mechanism_revision(policy, record):
    """Find an earlier mechanism round with identical failed gates and near-identical gains."""
    if record.get("kind") != "mechanism":
        return None
    failed = set(record.get("failed_gates", []))
    try:
        gains = [float(record["per_seed"][s]["measurements"]["gain_vs_bare_px"]) for s in ("3", "4", "5")]
    except (KeyError, TypeError, ValueError):
        return None
    for rev in policy.get("revision_log", []):
        if rev.get("version", 0) <= 1 or rev.get("round") == record.get("round"):
            continue
        ev = rev.get("evidence") or {}
        pf, pg = ev.get("failed_gates"), ev.get("gains_vs_bare_px")
        if not isinstance(pf, list) or not isinstance(pg, list) or len(pg) != 3:
            continue
        if set(pf) != failed:
            continue
        try:
            diffs = [abs(a - float(b)) for a, b in zip(gains, pg)]
        except (TypeError, ValueError):
            continue
        if max(diffs) <= EQUIVALENCE_MAX_GAIN_DIFF_PX:
            return {"round": rev.get("round"), "trigger": rev.get("trigger"),
                    "max_gain_delta_px": round(max(diffs), 3), "version": rev.get("version")}
    return None


def revise_policy(policy, record):
    """Evidence-driven policy revision. Called after a measured round; appends once per round."""
    failed = record["failed_gates"]
    gains = [record["per_seed"][s]["measurements"].get("gain_vs_bare_px") for s in ("3", "4", "5")]
    numeric = [g for g in gains if isinstance(g, (int, float))]
    trigger = None; change = None
    if "beats_zero_update_ablation" in failed and len(numeric) == 3 and max(numeric) < policy["min_gain_px"]:
        trigger = f"{record['round']}:beats_zero_update_ablation(max_gain_px={max(numeric):.3f}<min_gain_px={policy['min_gain_px']})"
        change = ("Add counterfactual-control rule at top priority: when every seed's gain over zero-update H3 is below min_gain_px, no visual credit is allowed. "
                  "The next proposal must name a structural control change (e.g. stronger local latent anchoring) AND report per-seed vs_bare_mae/gain; a same-mechanism strength tweak is registered as ablation only, never as an accepted new iteration.")
    proxy_retire = False
    review_keys = ("identity_unique_car_vault", "vault_handwheel_unique", "flip_direction_and_roof_chassis_visibility_correct", "timing_within_tolerance")
    geom_fail = [g for g in review_keys if g in failed]
    if (trigger is None and record.get("kind") == "mechanism" and len(numeric) == 3
            and min(numeric) >= PROXY_GAIN_RETIRE_PX and len(geom_fail) >= 2):
        trigger = f"{record['round']}:proxy_gain_without_fidelity(min_gain_px={min(numeric):.3f}>=retire_px={PROXY_GAIN_RETIRE_PX})"
        change = ("Reference-latent pull (LSRA) bought 7-10 px MAE proximity but introduced double-exposure/ghosted vehicles and duplicated vault faces; retire that mechanism. Next hypothesis must keep g003 LRAG as parent, target occlusion/unique geometry, and pass decoded-frame review; a pixel-MAE gain can never override a review veto.")
        proxy_retire = True
    elif trigger is None:
        # if glow caused failure without control failure, add/reinforce a rule
        if "no_unsourced_glow" in failed:
            trigger = f"{record['round']}:no_unsourced_glow"
            change = "Add late-glow rule: impose dark-region anchoring on inverted frames and keep orange blob detector as a required review trigger."
            policy["_pending_glow"] = {"id": f"late-glow-v{policy['version'] + 1}", "added_version": policy["version"] + 1, "trigger": "no_unsourced_glow", "priority": 15,
                "proposal": "evidence-revised late-glow rule: inverted-chassis late frames still show a measured orange blob; add dark-region/inverted-time anchoring and keep the blob as a veto until reviewed as a sourced spark."}
    equiv = _equivalent_mechanism_revision(policy, record)
    if equiv is not None:
        # Same failed gates and the same measured gain as an earlier mechanism round:
        # do not mint another identical rule; escalate to a research-strategy revision.
        prior = equiv["round"]; delta = equiv["max_gain_delta_px"]
        trigger = f"{record['round']}:equivalent_failure_vs_{prior}(max_gain_delta_px={delta})"
        change = (f"{record['round']} repeated the same failed gates as {prior} with per-seed gain over bare within {delta} px; "
                  "stop tuning/incrementally extending the reference-latent distance-anchor family and change the control schedule instead. "
                  "A repeated warning appended as another identical rule is not research progress.")
        policy.pop("_pending_glow", None)
        proxy_retire = False
    else:
        equiv = None
    if trigger is None: return False
    for r in policy.get("revision_log", []):
        if r.get("trigger", "").startswith(record["round"] + ":"): return False
    v = policy["version"] + 1
    policy["version"] = v
    policy["revision_log"].append({"version": v, "trigger": trigger, "change": change, "round": record["round"],
                                   "evidence": {"gains_vs_bare_px": gains, "failed_gates": failed,
                                                "equivalent_to": (equiv or {}).get("round"),
                                                "max_gain_delta_px": (equiv or {}).get("max_gain_delta_px")}})
    # concrete rule added/modified for next generation
    if "beats_zero_update_ablation" in failed:
        policy["rules"] = [r for r in policy["rules"] if r.get("id") != "counterfactual-control-v2"]
        policy["rules"].append({"id": "counterfactual-control-v2", "added_version": v, "trigger": "beats_zero_update_ablation", "priority": 20,
                                "proposal": "evidence-revised control rule: every seed's measured gain was below the registered margin; the next mechanism must move the local latent control point and show per-seed distance-to-bare and gain over bare (same-seed control). Reject any candidate whose only change is a strength/name tweak."})
    if "_pending_glow" in policy:
        g = policy.pop("_pending_glow"); policy["rules"] = [r for r in policy["rules"] if r.get("id") != g["id"]]; policy["rules"].append(g)
    if proxy_retire:
        rules = []
        for r in policy["rules"]:
            if r.get("id") == f"visual-fidelity-v{v}":
                continue
            if r.get("trigger") in geom_fail:
                r = dict(r)
                if not str(r.get("proposal", "")).startswith("v5 retire-LSRA guidance"):
                    r["proposal"] = ("v5 retire-LSRA guidance: reference-latent pulling caused double exposure and ghosted vehicles; do NOT repeat or tune it. " + r.get("proposal", ""))
            rules.append(r)
        rules.append({"id": f"visual-fidelity-v{v}", "added_version": v, "trigger": geom_fail[0], "priority": 30,
                      "proposal": ("evidence-revised v5 rule: g004 LSRA had 7.68/9.04/9.70 px MAE gain over bare H3 yet double-exposed car/vault and duplicated vault faces. Retire reference-latent pull; keep the g003 LRAG parent and change a decoded-frame/occlusion control mechanism. Before submitting, require a visual counterexample check for double exposure; never credit pixel proximity over identity/geometry review.")})
        policy["rules"] = rules
    if equiv is not None:
        directive = (
            f"evidence-revised v{v} research-strategy rule: {record['round']} (latent-MSE loss on g005) and {equiv['round']} "
            f"(LRAG gradient) failed the SAME gates {sorted(failed)} with gains over bare within {equiv['max_gain_delta_px']} px/seed; "
            "two mechanism rounds after g001 opened no gate. FREEZE the reference-latent distance-anchor family: do not tune eta/weight, "
            "do not repeat direct latent pull (LSRA), and do not log another identical glow rule as progress. "
            "Next hypothesis must change the CONTROL SCHEDULE, not the weight, and name one primary failed gate: keep same-time semantic "
            "prototypes for appearance, but temporally shift ONLY the local owner-cell geometry anchor ahead (W=12 frames, ~0.5 s) so the "
            "collision/roll is pulled earlier; predict timing_within_tolerance improves while identity/handwheel uniqueness do not regress. "
            "Run the same-seed three-card test as a mechanism (code gate) and state falsification up front. Pixel gain never overrides any "
            "review veto; an equivalent failure ends this family rather than buying another round.")
        policy["rules"] = [r for r in policy["rules"] if r.get("trigger") != STRATEGY_TRIGGER]
        policy["rules"].append({"id": f"research-strategy-v{v}", "added_version": v, "trigger": STRATEGY_TRIGGER,
                                "priority": 40, "proposal": directive})
    return True

def proposals(state, policy):
    last = state.get("last_round")
    if not last or last not in state["rounds"]: return []
    failed = state["rounds"][last].get("failed_gates", [])
    out = []
    strategy = [r for r in policy["rules"] if r.get("trigger") == STRATEGY_TRIGGER and r.get("added_version", 1) <= policy["version"]]
    strategy.sort(key=lambda r: -r.get("added_version", 0))
    if strategy:
        r = strategy[0]
        out.append({"rule": r.get("id", STRATEGY_TRIGGER), "priority": r["priority"], "proposal": r["proposal"], "directive": True})
    rules = [r for r in policy["rules"] if failed_gates_match(r, failed) and r.get("added_version", 1) <= policy["version"]]
    rules.sort(key=lambda r: (-r["priority"], r.get("id", r["trigger"])))
    seen_triggers = set()
    for r in rules:
        if r["trigger"] in seen_triggers: continue
        seen_triggers.add(r["trigger"])
        out.append({"rule": r.get("id", r["trigger"]), "priority": r["priority"], "proposal": r["proposal"]})
    return out

def failed_gates_match(rule, failed):
    return rule["trigger"] in failed

def next_action(state, policy):
    last = state.get("last_round")
    if not last or last not in state["rounds"]:
        return {"action": "no adjudicated round yet", "failures": []}
    rec = state["rounds"][last]
    if rec.get("verdict") == "ACCEPTED":
        return {"round": "hold", "action": "ACCEPTED on all registered gates; next step is fresh-template validation or stop per budget; this controller never autonomously promotes to product.", "failures": []}
    num = int(last[1:]) + 1 if last.startswith("g") else 1
    return {"round": f"g{num:03d}", "last_round": last, "last_verdict": rec.get("verdict"),
            "failures": rec.get("failed_gates", []), "unverified": rec.get("unverified", []),
            "policy_version": policy["version"], "actions": proposals(state, policy),
            "still_needs_agent": ["author/normalize a mechanism with a code change that passes gate.py (not constants-only)", "run three cards on idle cards and collect real video hashes", "register per-seed visual review flags; all gate failures are vetoes even if others pass", "publish per-round evidence/media to main"],
            "required_gates_unchanged": GATES}

def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status"); sub.add_parser("next"); sub.add_parser("revise")
    g = sub.add_parser("gate"); g.add_argument("--parent", required=True); g.add_argument("--candidate", required=True); g.add_argument("--round", required=True)
    r = sub.add_parser("record"); r.add_argument("--obs", required=True); r.add_argument("--no-policy-update", action="store_true")
    a = ap.parse_args(); state, policy = load()
    if a.cmd == "status":
        print(json.dumps({"rounds": {k: {"verdict": v.get("verdict"), "kind": v.get("kind"), "failed_gates": v.get("failed_gates")} for k, v in state["rounds"].items()}, "policy_version": policy["version"]}, indent=2, ensure_ascii=False)); return
    if a.cmd == "next":
        print(json.dumps(next_action(state, policy), indent=2, ensure_ascii=False)); return
    if a.cmd == "revise":
        last = state.get("last_round"); changed = revise_policy(policy, state["rounds"][last]) if last else False
        save(state, policy); print("policy_version", policy["version"], "changed", changed); return
    if a.cmd == "gate":
        res = classify(a.parent, a.candidate); res["round"] = a.round
        out = HERE / "evidence" / f"gate-{Path(a.parent).parent.name}-to-{a.round}.json"; out.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n")
        print(res["verdict"], res.get("reason", "")); raise SystemExit(0 if res["verdict"].startswith("PASS") else 2)
    if a.cmd == "record":
        obs = json.loads(Path(a.obs).read_text()); rec = adjudicate(obs, policy)
        state["rounds"][rec["round"]] = rec; state["last_round"] = rec["round"]; state["policy_version"] = policy["version"]
        if not a.no_policy_update and revise_policy(policy, rec):
            rec["policy_revised_after"] = policy["version"]
        state["policy_version"] = policy["version"]; state["next"] = next_action(state, policy)
        save(state, policy); print(json.dumps({"round": rec["round"], "verdict": rec["verdict"], "failed_gates": rec["failed_gates"], "policy_version": policy["version"], "next": state["next"]}, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
