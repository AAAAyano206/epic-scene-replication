#!/usr/bin/env python3
"""G49 re-entrant controller: plan -> submit -> collect -> review-check -> revise.

Design:
  * state is persisted atomically in controller/state.json under an flock;
  * duplicate submissions are refused; unknown launch status is never
    automatically resubmitted;
  * collect verifies real take bytes against the recorded sha256 and rejects
    duplicate video hashes across tasks;
  * review-check recomputes the frozen G48 machine gate with tools/evaluate.py
    and binding hashes; it never accepts externally supplied boolean summaries;
  * revise mechanically verifies an agent-authored rule pack against real
    failure keys and emits a pending-validation policy; no success is invented.

External transport is injected via environment variables, never stored in the
public tree:
  G49_SUBMIT_CMD  shell command reading G49_TASK_{GEN,NAME,ARM,SEED,MODE,SHA}
  G49_COLLECT_CMD shell command reading G49_TASK_{GEN,NAME,ARM,SEED,MODE,SHA};
                  must copy the raw take to takes/<name>.mp4 and write
                  .runtime/g49/collect/<name>.json with remote hashes/receipts.
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path

G49_DEFAULT = Path(__file__).resolve().parents[1]
ROOT_DEFAULT = G49_DEFAULT.parents[1]
SEEDS = [9653171, 9653172, 9653173]
ARMS = [
    {"arm": "zero", "mode": "zero", "plan": None},
    {"arm": "correct", "mode": "correct", "plan": "artifacts/warp-correct.npz"},
    {"arm": "reversed", "mode": "reversed", "plan": "artifacts/warp-reversed.npz"},
]
REVIEW_FIELDS = [
    "single_vehicle_single_vault",
    "single_handwheel",
    "roll_direction_matches_geometry",
    "roof_contact_timing",
]
ALLOWED_REVIEW = {"pass", "fail", "unknown"}
CONF_OK = {"high", "medium"}


def utcnow() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def sha256_obj(obj) -> str:
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def write_json(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(p)


class Controller:
    def __init__(self, g49: Path = G49_DEFAULT, root: Path = ROOT_DEFAULT):
        self.g49 = Path(g49).resolve()
        self.root = Path(root).resolve()
        self.state_path = self.g49 / "controller/state.json"
        self.lock_path = self.g49 / "controller/state.lock"
        self.rounds = self.g49 / "controller/rounds"

    @contextlib.contextmanager
    def lock(self):
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        with self.lock_path.open("a+") as lf:
            fcntl.flock(lf, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lf, fcntl.LOCK_UN)

    def load_state(self) -> dict:
        if self.state_path.is_file():
            return json.loads(self.state_path.read_text())
        return {"schema": "g49-controller-state/1", "generations": {}, "seen_video_sha256": {}, "events": []}

    def save_state(self, st: dict) -> None:
        write_json(self.state_path, st)

    def event(self, st: dict, kind: str, **fields) -> None:
        st.setdefault("events", []).append({"utc": utcnow(), "event": kind, **fields})
        if len(st["events"]) > 500:
            st["events"] = st["events"][-500:]

    def code_hashes(self) -> dict:
        files = [
            "h3/qwerty_guidance.py",
            "h3/sitecustomize.py",
            "h3/launch.sh",
            "h3/run49.sh",
            "h3/start49.sh",
            "tools/evaluate.py",
            "tools/signed_roll.py",
            "tools/geometry_maps.py",
            "evidence/reviewer-calibration.json",
            "review/calibration_points.json",
            "inputs/prompt.txt",
            "inputs/hero.png",
            "inputs/end.png",
            "artifacts/warp-correct.npz",
            "artifacts/warp-reversed.npz",
        ]
        out = {}
        for rel in files:
            p = self.g49 / rel
            out[rel] = sha256_file(p) if p.is_file() else None
        return out

    def plan_path(self, gen: str) -> Path:
        return self.rounds / f"{gen}-plan.json"

    def make_plan(self, gen: str, algorithm: str, hypothesis: str = "", policy: str | None = None) -> dict:
        tasks = []
        for seed_idx, seed in enumerate(SEEDS, 1):
            for arm in ARMS:
                name = f"{gen}-{arm['arm']}-s{seed_idx}"
                tasks.append(
                    {
                        "name": name,
                        "gen": gen,
                        "arm": arm["arm"],
                        "mode": arm["mode"],
                        "seed": seed,
                        "plan": arm["plan"],
                        "warp_steps": 5 if arm["arm"] != "zero" else 0,
                    }
                )
        body = {
            "schema": "g49-plan/1",
            "gen": gen,
            "algorithm": algorithm,
            "hypothesis": hypothesis,
            "policy": policy,
            "seeds": SEEDS,
            "arms": ARMS,
            "steps": 14,
            "flow_shift": 3.8,
            "prompt": "inputs/prompt.txt",
            "first": "inputs/hero.png",
            "last": "inputs/end.png",
            "pre_registration": "README.md",
            "code_hashes": self.code_hashes(),
            "tasks": tasks,
        }
        body["plan_sha256"] = sha256_obj(body)
        return body

    def cmd_plan(self, args) -> int:
        with self.lock():
            st = self.load_state()
            p = self.plan_path(args.gen)
            if p.exists():
                existing = json.loads(p.read_text())
                if args.algorithm and existing.get("algorithm") != args.algorithm:
                    print(f"plan exists with different algorithm: {existing.get('algorithm')}", file=sys.stderr)
                    return 2
                print(f"plan exists: {p.name} sha256={existing.get('plan_sha256')}")
                return 0
            if not args.gen or not args.algorithm:
                print("--gen and --algorithm required for new plan", file=sys.stderr)
                return 2
            if self.g49.joinpath(args.gen).exists():
                print("unexpected existing generation path", file=sys.stderr)
                return 2
            plan = self.make_plan(args.gen, args.algorithm, args.hypothesis or "", args.policy)
            write_json(p, plan)
            g = st["generations"].setdefault(args.gen, {"plan": p.name, "plan_sha256": plan["plan_sha256"], "tasks": {}})
            for t in plan["tasks"]:
                g["tasks"].setdefault(t["name"], {"status": "planned"})
            self.event(st, "plan", gen=args.gen, plan_sha256=plan["plan_sha256"], algorithm=args.algorithm)
            self.save_state(st)
            print(f"planned {len(plan['tasks'])} tasks sha256={plan['plan_sha256']}")
            return 0

    def verify_plan(self, plan: dict) -> tuple[bool, str]:
        body = {k: v for k, v in plan.items() if k != "plan_sha256"}
        if sha256_obj(body) != plan.get("plan_sha256"):
            return False, "plan_sha256_mismatch"
        if plan.get("schema") != "g49-plan/1":
            return False, "schema"
        return True, ""

    def cmd_submit(self, args) -> int:
        with self.lock():
            st = self.load_state()
            p = self.plan_path(args.gen)
            if not p.is_file():
                print("plan missing", file=sys.stderr)
                return 2
            plan = json.loads(p.read_text())
            ok, err = self.verify_plan(plan)
            if not ok:
                print(f"plan invalid: {err}", file=sys.stderr)
                return 2
            tasks = {t["name"]: t for t in plan["tasks"]}
            if args.name not in tasks:
                print("unknown task", file=sys.stderr)
                return 2
            task = tasks[args.name]
            gen_state = st["generations"][args.gen]
            rec = gen_state["tasks"].setdefault(args.name, {"status": "planned"})
            if rec["status"] != "planned":
                print(f"refuse duplicate submit; status={rec['status']}", file=sys.stderr)
                return 3
            if rec.get("submit_attempted"):
                print("refuse duplicate submit; previous attempt unknown", file=sys.stderr)
                return 3
            h = plan["code_hashes"]
            if args.gen == "g1":
                for rel, expected in h.items():
                    cur = sha256_file(self.g49 / rel) if (self.g49 / rel).is_file() else None
                    if cur != expected:
                        print(f"code hash changed since plan: {rel}", file=sys.stderr)
                        return 2
            cmd = os.environ.get("G49_SUBMIT_CMD")
            if not cmd:
                print("G49_SUBMIT_CMD not set; refusing to fake submission", file=sys.stderr)
                return 2
            env = os.environ.copy()
            env.update(
                {
                    "G49_TASK_GEN": args.gen,
                    "G49_TASK_NAME": args.name,
                    "G49_TASK_ARM": task["arm"],
                    "G49_TASK_SEED": str(task["seed"]),
                    "G49_TASK_MODE": task["mode"],
                    "G49_TASK_SHA": plan["plan_sha256"],
                    "G49_H3_BASE": env.get("G49_H3_BASE", ""),
                }
            )
            rec["submit_attempted"] = True
            rec["submit_utc"] = utcnow()
            try:
                r = subprocess.run(["/bin/bash", "-lc", cmd], capture_output=True, text=True, timeout=90, env=env, cwd=str(self.root))
                rc = r.returncode
                out = (r.stdout or "").strip()
                errout = (r.stderr or "").strip()
            except Exception as exc:
                rc, out, errout = -1, "", repr(exc)
            # private raw receipts only
            priv = self.root / ".runtime/g49/receipts"
            priv.mkdir(parents=True, exist_ok=True)
            (priv / f"{args.name}-submit.txt").write_text(f"utc={utcnow()} rc={rc}\nSTDOUT:\n{out}\nSTDERR:\n{errout}\n")
            marker = f"LAUNCHED-{args.name}"
            exists_marker = f"EXISTS-{args.name}"
            if rc == 0 and marker in out:
                rec["status"] = "submitted"
                rec["submit_receipt_sha256"] = sha256_obj({"rc": rc, "out": out})
                self.event(st, "submit_launched", gen=args.gen, name=args.name)
                print(f"submitted {args.name}")
                self.save_state(st)
                return 0
            rec["status"] = "launch_unknown"
            rec["unknown_reason"] = "remote_exists" if (exists_marker in out or rc == 3) else "unknown_or_failed_submit"
            self.event(st, "submit_unknown", gen=args.gen, name=args.name, reason=rec["unknown_reason"])
            self.save_state(st)
            print(f"launch_unknown {args.name}: {rec['unknown_reason']}", file=sys.stderr)
            return 3

    def cmd_collect(self, args) -> int:
        with self.lock():
            st = self.load_state()
            p = self.plan_path(args.gen)
            if not p.is_file():
                print("plan missing", file=sys.stderr)
                return 2
            plan = json.loads(p.read_text())
            ok, err = self.verify_plan(plan)
            if not ok:
                print(f"plan invalid: {err}", file=sys.stderr)
                return 2
            tasks = {t["name"]: t for t in plan["tasks"]}
            names = [args.name] if args.name else list(tasks)
            gen_state = st["generations"][args.gen]
            changed = False
            results = []
            for name in names:
                if name not in tasks:
                    print(f"unknown task {name}", file=sys.stderr)
                    return 2
                rec = gen_state["tasks"][name]
                if rec["status"] == "collected":
                    results.append((name, "already_collected"))
                    continue
                if rec["status"] not in ("submitted", "launch_unknown", "duplicate"):
                    results.append((name, f"not_submitted:{rec['status']}"))
                    continue
                # A duplicate record may be re-examined by collect: same-seed
                # zero-arm byte identity is an expected deterministic control
                # replica, not a failed or colliding take (see below).
                if args.name and rec["status"] == "launch_unknown" and not args.allow_unknown:
                    print(f"{name} launch_unknown; reconcile remote before collect with --allow-unknown", file=sys.stderr)
                    return 3
                cmd = os.environ.get("G49_COLLECT_CMD")
                if not cmd:
                    print("G49_COLLECT_CMD not set", file=sys.stderr)
                    return 2
                env = os.environ.copy()
                env.update(
                    {
                        "G49_TASK_GEN": args.gen,
                        "G49_TASK_NAME": name,
                        "G49_TASK_ARM": tasks[name]["arm"],
                        "G49_TASK_SEED": str(tasks[name]["seed"]),
                        "G49_TASK_MODE": tasks[name]["mode"],
                        "G49_TASK_SHA": plan["plan_sha256"],
                        "G49_H3_BASE": env.get("G49_H3_BASE", ""),
                    }
                )
                try:
                    r = subprocess.run(["/bin/bash", "-lc", cmd], capture_output=True, text=True, timeout=180, env=env, cwd=str(self.root))
                    rc, out, errout = r.returncode, (r.stdout or "").strip(), (r.stderr or "").strip()
                except Exception as exc:
                    rc, out, errout = -1, "", repr(exc)
                priv = self.root / ".runtime/g49/receipts"
                priv.mkdir(parents=True, exist_ok=True)
                (priv / f"{name}-collect.txt").write_text(f"utc={utcnow()} rc={rc}\nSTDOUT:\n{out}\nSTDERR:\n{errout}\n")
                cpath = self.root / ".runtime/g49/collect" / f"{name}.json"
                if rc != 0 or not cpath.is_file():
                    rec["last_collect_error"] = f"collect_cmd_rc={rc}"
                    self.event(st, "collect_failed", gen=args.gen, name=name, rc=rc)
                    self.save_state(st)
                    results.append((name, "collect_failed"))
                    continue
                meta = json.loads(cpath.read_text())
                take = self.g49 / "takes" / f"{name}.mp4"
                problems = []
                if not take.is_file() or take.stat().st_size == 0:
                    problems.append("local_take_missing")
                local_sha = sha256_file(take) if take.is_file() else None
                if meta.get("video_sha256") != local_sha:
                    problems.append("local_sha_mismatch")
                if meta.get("remote_sha256") and meta["remote_sha256"] != local_sha:
                    problems.append("remote_sha_mismatch")
                if not meta.get("done") or not meta.get("receipt"):
                    problems.append("missing_done_or_receipt")
                if meta.get("task_plan_sha256") not in (None, plan["plan_sha256"]):
                    problems.append("task_plan_mismatch")
                if problems:
                    rec["collect_problems"] = problems
                    self.event(st, "collect_rejected", gen=args.gen, name=name, problems=problems)
                    self.save_state(st)
                    results.append((name, "rejected:" + ",".join(problems)))
                    continue
                dup = st["seen_video_sha256"].get(local_sha)
                zero_replica = False
                if dup and dup != name:
                    # Same-seed zero arm has no guidance and is deterministic on
                    # the same H3/inputs: a byte-identical repeat across
                    # generations is the expected control replica. Record it as
                    # collected but keep duplicate_of / control_replica flags;
                    # it adds no independent replicate to any acceptance count.
                    zero_replica = ("-zero-s" in name and "-zero-s" in dup
                                    and name.rsplit("-zero-s", 1)[1] == dup.rsplit("-zero-s", 1)[1])
                    if not zero_replica:
                        rec["status"] = "duplicate"
                        rec["duplicate_of"] = dup
                        rec["video_sha256"] = local_sha
                        self.event(st, "duplicate_video", gen=args.gen, name=name, duplicate_of=dup, sha256=local_sha)
                        self.save_state(st)
                        results.append((name, f"duplicate_of:{dup}"))
                        continue
                if not dup or dup == name:
                    st["seen_video_sha256"][local_sha] = name
                rec.update(
                    {
                        "status": "collected",
                        "collected_utc": utcnow(),
                        "video_sha256": local_sha,
                        "bytes": take.stat().st_size,
                        "remote_code": meta.get("remote_code"),
                        "done": True,
                        "receipt_sha256": meta.get("receipt_sha256"),
                        "qwerty_log_sha256": meta.get("qwerty_log_sha256"),
                        "clock": meta.get("clock"),
                        "collect_meta": {k: v for k, v in meta.items() if k not in ("receipt_text",)},
                    }
                )
                if zero_replica:
                    rec["duplicate_of"] = dup
                    rec["control_replica"] = True
                    rec["control_replica_note"] = "byte-identical same-seed zero arm across generations; deterministic control, not an independent replicate"
                self.event(st, "collected_zero_replica" if zero_replica else "collected", gen=args.gen, name=name, sha256=local_sha, bytes=take.stat().st_size, duplicate_of=dup if zero_replica else None)
                self.save_state(st)
                changed = True
                results.append((name, "collected"))
            print(json.dumps({"gen": args.gen, "results": results}, ensure_ascii=False))
            return 0 if all(s in ("collected", "already_collected") for _, s in results) else 1

    def cmd_prepare_reviews(self, args) -> int:
        """Pull reviewed JSON bindings and validate; prepare gate input only."""
        # Kept as a thin helper; actual review-check below is authoritative.
        return self.cmd_review_check(args)

    def _eval_frozen(self, media: Path, review_file: Path, blind_id: str, out_path: Path) -> dict:
        r = subprocess.run(
            [
                sys.executable,
                str(self.g49 / "tools/evaluate.py"),
                "--video",
                str(media),
                "--review",
                str(review_file),
                "--review-id",
                blind_id,
                "--out",
                str(out_path),
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if r.returncode != 0 or not out_path.is_file():
            return {"error": f"evaluate_rc={r.returncode}", "stderr": r.stderr[-500:]}
        return json.loads(out_path.read_text())

    def cmd_review_check(self, args) -> int:
        with self.lock():
            st = self.load_state()
            p = self.plan_path(args.gen)
            if not p.is_file():
                print("plan missing", file=sys.stderr)
                return 2
            plan = json.loads(p.read_text())
            ok, err = self.verify_plan(plan)
            if not ok:
                print(f"plan invalid: {err}", file=sys.stderr)
                return 2
            gen_state = st["generations"][args.gen]
            tasks = {t["name"]: t for t in plan["tasks"]}
            missing = [n for n in tasks if gen_state["tasks"].get(n, {}).get("status") != "collected"]
            if missing:
                print(f"not all tasks collected: {missing[:3]} (+{max(0,len(missing)-3)})", file=sys.stderr)
                return 3
            review_path = Path(args.review).resolve()
            blind_path = Path(args.blind_map).resolve()
            if not review_path.is_file() or not blind_path.is_file():
                print("review or blind map missing", file=sys.stderr)
                return 2
            review = json.loads(review_path.read_text())
            blind = json.loads(blind_path.read_text())
            if set(blind.keys()) != set(tasks.keys()) or len(set(blind.values())) != len(blind):
                print("blind map does not biject task names <-> blind ids", file=sys.stderr)
                return 2
            if set(blind.values()) != set(review.keys()):
                print("review keys do not match blind ids", file=sys.stderr)
                return 2
            review_sha = sha256_file(review_path)
            blind_sha = sha256_file(blind_path)
            per_seed = {}
            failure_keys = set()
            appearance_fail = False
            any_low_conf = False
            eval_dir = self.g49 / "evidence" / f"{args.gen}-eval"
            eval_dir.mkdir(parents=True, exist_ok=True)
            task_results = {}
            for name, task in tasks.items():
                blind_id = blind[name]
                rec = review[blind_id]
                media = self.g49 / "media" / f"{name}-96.mp4"
                if not media.is_file():
                    print(f"missing media for {name}", file=sys.stderr)
                    return 2
                # Reject non-string/unknown structure values before calling evaluator.
                bad = []
                for fld in REVIEW_FIELDS:
                    v = rec.get(fld)
                    if not isinstance(v, str) or v not in ALLOWED_REVIEW:
                        bad.append(fld)
                rtype = rec.get("reviewer_type")
                if rtype not in ("agent", "human", "model"):
                    bad.append("reviewer_type")
                if bad:
                    print(f"{blind_id}: invalid review values {bad}", file=sys.stderr)
                    return 2
                ev = self._eval_frozen(media, review_path, blind_id, eval_dir / f"{name}.json")
                if "error" in ev:
                    print(f"{blind_id}: frozen evaluator error {ev}", file=sys.stderr)
                    return 2
                signed_roll_visual = rec.get("signed_roll_visual", "uncertain")
                signed_conf = rec.get("signed_roll_confidence", "low")
                condition_match = rec.get("condition_direction_matches", "unknown")
                appearance = rec.get("photographic_appearance_preserved", "unknown")
                evidence_rel = rec.get("signed_roll_evidence_file")
                ev_ok = False
                ev_sha = None
                if isinstance(evidence_rel, str) and evidence_rel:
                    ep = (self.g49 / evidence_rel).resolve()
                    if str(ep).startswith(str(self.g49.resolve())) and ep.is_file():
                        ev_sha = sha256_file(ep)
                        ej = json.loads(ep.read_text())
                        ev_ok = (
                            ej.get("direction") == signed_roll_visual
                            and ej.get("confidence") == signed_conf
                        )
                low = signed_conf not in CONF_OK
                if low:
                    any_low_conf = True
                failures = []
                unknowns = []
                for fld in REVIEW_FIELDS:
                    if rec[fld] == "fail":
                        failures.append(fld)
                    elif rec[fld] != "pass":
                        unknowns.append(fld)
                if ev["machine"].get("late_orange_candidate"):
                    failures.append("late_orange_candidate")
                if not ev["machine"].get("decoded"):
                    failures.append("decode_failed")
                if appearance == "fail":
                    appearance_fail = True
                    failures.append("photographic_appearance_failed")
                elif appearance != "pass":
                    unknowns.append("photographic_appearance_unknown")
                if not ev_ok:
                    failures.append("signed_roll_evidence_unbound_or_mismatch")
                if low:
                    failures.append("signed_roll_low_confidence")
                # Arm-specific signed direction / condition gate
                arm = task["arm"]
                if arm == "correct":
                    if signed_roll_visual != "clockwise":
                        failures.append("direction_not_clockwise")
                    if condition_match != "pass":
                        failures.append("condition_direction_not_pass")
                    if rec["roll_direction_matches_geometry"] != "pass":
                        failures.append("roll_direction_matches_geometry")
                    task_pass = ev["verdict"] == "PASS" and not failures and not unknowns
                    mode_pass = task_pass
                elif arm == "reversed":
                    # Physical geometry field is expected fail for a successful counterfactual.
                    # Do not count that expected physical-direction fail as a counterfactual
                    # failure; the signed direction + condition gate below is authoritative.
                    failures = [f for f in failures if f != "roll_direction_matches_geometry"]
                    unknowns = [u for u in unknowns if u != "roll_direction_matches_geometry"]
                    if signed_roll_visual != "counterclockwise":
                        failures.append("direction_not_counterclockwise")
                    if condition_match != "pass":
                        failures.append("condition_direction_not_pass")
                    diag_fail = []
                    for fld in ("single_vehicle_single_vault", "single_handwheel", "roof_contact_timing"):
                        if rec[fld] != "pass":
                            diag_fail.append(fld)
                    if ev["machine"].get("late_orange_candidate"):
                        diag_fail.append("late_orange_candidate")
                    if appearance != "pass":
                        diag_fail.append("photographic_appearance_preserved")
                    if signed_roll_visual != "counterclockwise":
                        diag_fail.append("signed_roll_visual")
                    if condition_match != "pass":
                        diag_fail.append("condition_direction_matches")
                    if low or not ev_ok:
                        diag_fail.append("signed_roll_evidence_low_or_unbound")
                    if ev["machine"].get("late_orange_candidate"):
                        diag_fail.append("late_orange_candidate")
                    task_pass = (not diag_fail)
                    mode_pass = task_pass
                    failures = list(dict.fromkeys(failures + diag_fail))
                else:
                    # zero arm: no condition expected; record observed state
                    task_pass = None
                    mode_pass = None
                for fld in ev["review"].get("fields", {}):
                    pass
                task_results[name] = {
                    "task": task,
                    "blind_id": blind_id,
                    "media": f"media/{name}-96.mp4",
                    "media_sha256": sha256_file(media),
                    "review_record_sha256": sha256_obj(rec),
                    "reviewer_type": rtype,
                    "reviewer": rec.get("reviewer"),
                    "confidence": rec.get("confidence"),
                    "fields": {fld: rec[fld] for fld in REVIEW_FIELDS},
                    "signed_roll_visual": signed_roll_visual,
                    "signed_roll_confidence": signed_conf,
                    "condition_direction_matches": condition_match,
                    "photographic_appearance_preserved": appearance,
                    "signed_roll_evidence_file": evidence_rel,
                    "signed_roll_evidence_sha256": ev_sha,
                    "g48_frozen_gate": {
                        "verdict": ev["verdict"],
                        "reasons": ev["reasons"],
                        "machine": ev["machine"],
                        "evaluator": ev["evaluator"],
                    },
                    "task_pass": task_pass,
                    "failures": sorted(set(failures)),
                    "unknowns": sorted(set(unknowns)),
                }
                if arm in ("correct", "reversed"):
                    failure_keys.update(failures)
                    failure_keys.update(unknowns)
                # per seed assembly
                s = per_seed.setdefault(
                    str(task["seed"]),
                    {"seed": task["seed"], "correct": None, "reversed": None, "zero": None},
                )
                s[arm] = task_pass
            # duplicates across arms/seeds must not count
            hashes = {}
            for name, tr in task_results.items():
                h = tr["media_sha256"]
                if h in hashes and tr["task"]["arm"] != "zero" and hashes[h]["arm"] != "zero":
                    failure_keys.add("duplicate_video_across_arms")
                    tr["failures"].append("duplicate_video_across_arms")
                hashes[h] = tr["task"]
            control_supported = True
            seed_summary = {}
            for seed, arms in per_seed.items():
                c = arms.get("correct") is True
                r = arms.get("reversed") is True
                seed_summary[seed] = {"correct_pass": c, "reversed_diagnostic_pass": r, "both": bool(c and r)}
                if not (c and r):
                    control_supported = False
            if any_low_conf:
                control_supported = False
            if failure_keys:
                control_supported = False
            if args.gen == "g1" and any(seed_summary[s]["correct_pass"] is None for s in seed_summary):
                control_supported = False
            verdict = "CONTROL_SUPPORTED" if control_supported else "FAIL_OR_NOT_SUPPORTED"
            out = {
                "schema": "g49-round-evidence/1",
                "gen": args.gen,
                "created_utc": utcnow(),
                "plan_sha256": plan["plan_sha256"],
                "algorithm": plan.get("algorithm"),
                "seeds": SEEDS,
                "review_sha256": review_sha,
                "blind_map_sha256": blind_sha,
                "evaluator": task_results[next(iter(task_results))]["g48_frozen_gate"]["evaluator"],
                "evaluator_file_sha256": sha256_file(self.g49 / "tools/evaluate.py"),
                "reviewer_type": "agent",
                "not_human_acceptance": True,
                "per_task": task_results,
                "per_seed": seed_summary,
                "failure_keys": sorted(failure_keys),
                "any_low_confidence": any_low_conf,
                "control_claim_supported": bool(control_supported),
                "verdict": verdict,
                "note": "Reversed arm is diagnostic only; its physical roll_direction_matches_geometry fail is expected for a successful counterfactual and is judged separately via signed_roll_visual + condition_direction_matches + other structure/appearance gates.",
            }
            evp = self.g49 / "evidence" / f"{args.gen}-round.json"
            write_json(evp, out)
            gen_state["last_review"] = {"utc": utcnow(), "evidence": f"evidence/{args.gen}-round.json", "sha256": sha256_file(evp), "verdict": verdict, "control_claim_supported": bool(control_supported)}
            self.event(st, "review_check", gen=args.gen, verdict=verdict, control_claim_supported=bool(control_supported))
            self.save_state(st)
            print(json.dumps({"verdict": verdict, "control_claim_supported": bool(control_supported), "failure_keys": sorted(failure_keys), "per_seed": seed_summary, "evidence_sha256": sha256_file(evp)}, indent=2, ensure_ascii=False))
            return 0 if control_supported else 1

    def cmd_revise(self, args) -> int:
        with self.lock():
            st = self.load_state()
            evp = self.g49 / "evidence" / f"{args.gen}-round.json"
            if not evp.is_file():
                print("round evidence missing; run review-check first", file=sys.stderr)
                return 2
            ev = json.loads(evp.read_text())
            rule_path = Path(args.rule).resolve()
            if not rule_path.is_file():
                print("rule pack missing", file=sys.stderr)
                return 2
            rule = json.loads(rule_path.read_text())
            if rule.get("schema") != "g49-rule-pack/1":
                print("bad rule pack schema", file=sys.stderr)
                return 2
            if rule.get("from_gen") != args.gen:
                print("rule pack from_gen mismatch", file=sys.stderr)
                return 2
            if rule.get("claimed_success") not in (False, None):
                print("rule pack must not claim success", file=sys.stderr)
                return 2
            matched = set(rule.get("failure_keys_matched_all", []))
            actual = set(ev.get("failure_keys", []))
            if not matched or not matched.issubset(actual):
                print(f"rule pack failure keys not matched by real evidence: {sorted(matched - actual)}", file=sys.stderr)
                return 2
            if ev.get("control_claim_supported"):
                print("refuse revise on supported claim; handle new-seed validation instead", file=sys.stderr)
                return 2
            # require algorithm code hash changed relative to from_gen plan if available
            old_plan = json.loads(self.plan_path(args.gen).read_text())
            cur = self.code_hashes()
            changed_code = [rel for rel, h in cur.items() if old_plan.get("code_hashes", {}).get(rel) != h]
            if rule.get("require_code_change", True) and not changed_code:
                print("no algorithm/geometry code change detected since from_gen plan", file=sys.stderr)
                return 2
            policy = {
                "schema": "g49-policy/1",
                "version": int(rule.get("version", 2)),
                "policy_id": rule.get("policy_id", f"g49-{args.gen}-to-{rule.get('to_gen')}"),
                "from_gen": args.gen,
                "to_gen": rule.get("to_gen"),
                "evidence_sha256": sha256_file(evp),
                "failure_keys_matched": sorted(matched),
                "failure_keys_actual": sorted(actual),
                "hypothesis_id": rule.get("hypothesis_id"),
                "hypothesis": rule.get("hypothesis"),
                "algorithm": rule.get("algorithm"),
                "changes": rule.get("changes", []),
                "code_changed_since_from_gen": changed_code,
                "status": "pending_validation",
                "claimed_success": False,
                "stop_if": rule.get("stop_if", []),
                "created_utc": utcnow(),
                "note": "Agent-authored rule pack mechanically verified against real round failure keys; this is a pending hypothesis, not evidence of success.",
            }
            pp = self.g49 / "controller" / f"policy-v{policy['version']}.json"
            write_json(pp, policy)
            gen_state = st["generations"][args.gen]
            gen_state["revised_to"] = policy["to_gen"]
            gen_state["policy"] = str(pp.relative_to(self.g49))
            self.event(st, "revise", gen=args.gen, to_gen=policy["to_gen"], policy_sha256=sha256_file(pp))
            self.save_state(st)
            print(json.dumps({"policy": str(pp.relative_to(self.g49)), "sha256": sha256_file(pp), "code_changes": changed_code, "status": policy["status"]}, indent=2, ensure_ascii=False))
            return 0

    def cmd_status(self, args) -> int:
        st = self.load_state()
        out = {"utc": utcnow(), "generations": {}}
        for gen, g in st.get("generations", {}).items():
            counts = {}
            for rec in g.get("tasks", {}).values():
                counts[rec.get("status", "?")] = counts.get(rec.get("status", "?"), 0) + 1
            out["generations"][gen] = {
                "plan_sha256": g.get("plan_sha256"),
                "counts": counts,
                "last_review": g.get("last_review"),
                "revised_to": g.get("revised_to"),
            }
        print(json.dumps(out, indent=2, ensure_ascii=False))
        if args.write:
            gen = args.gen or (sorted(st.get("generations", {}))[-1] if st.get("generations") else "g1")
            g = out["generations"].get(gen, {})
            lines = [
                f"# G49 {gen} 简短状态", "",
                f"更新时间（UTC）：{out['utc']}", "",
                f"- plan sha256：`{g.get('plan_sha256')}`",
                f"- 任务计数：`{json.dumps(g.get('counts', {}), ensure_ascii=False)}`",
                f"- 最近审片：`{json.dumps(g.get('last_review'), ensure_ascii=False)}`",
                f"- 是否已修订：`{g.get('revised_to')}`",
                "- 详细证据见 `evidence/`、`review/`、`controller/state.json`。",
            ]
            (self.g49 / f"status-{gen}.md").write_text("\n".join(lines) + "\n")
        return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_plan = sub.add_parser("plan")
    p_plan.add_argument("--gen", required=True)
    p_plan.add_argument("--algorithm")
    p_plan.add_argument("--hypothesis", default="")
    p_plan.add_argument("--policy")
    p_sub = sub.add_parser("submit")
    p_sub.add_argument("--gen", required=True)
    p_sub.add_argument("--name", required=True)
    p_col = sub.add_parser("collect")
    p_col.add_argument("--gen", required=True)
    p_col.add_argument("--name")
    p_col.add_argument("--allow-unknown", action="store_true")
    p_rev = sub.add_parser("review-check")
    p_rev.add_argument("--gen", required=True)
    p_rev.add_argument("--review", required=True)
    p_rev.add_argument("--blind-map", required=True)
    p_r = sub.add_parser("revise")
    p_r.add_argument("--gen", required=True)
    p_r.add_argument("--rule", required=True)
    p_s = sub.add_parser("status")
    p_s.add_argument("--gen")
    p_s.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)
    c = Controller()
    if args.cmd == "plan":
        return c.cmd_plan(args)
    if args.cmd == "submit":
        return c.cmd_submit(args)
    if args.cmd == "collect":
        return c.cmd_collect(args)
    if args.cmd == "review-check":
        return c.cmd_review_check(args)
    if args.cmd == "revise":
        return c.cmd_revise(args)
    if args.cmd == "status":
        return c.cmd_status(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
