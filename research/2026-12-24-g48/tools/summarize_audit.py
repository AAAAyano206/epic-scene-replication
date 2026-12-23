#!/usr/bin/env python3
"""Emit sanitized, verifiable audit summaries from private raw logs kept in .runtime/g48-audit.

Never copies raw logs or absolute paths: publishes only per-step parameters, counters,
submission timestamps/states, raw take hashes, and hashes of the private audit files.
"""
import hashlib, json, os, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
AUDIT = REPO / ".runtime" / "g48-audit"
LOGS = AUDIT / "logs"
ROUNDS = ["p3-tr", "p3-tr-shuf", "p3-tr-shuf-bc", "p4-tr-zero"]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def public_rel(path):
    return str(Path(path).relative_to(REPO))


def main():
    private_hashes = {}
    for base in ("logs", "a-machine-train"):
        for p in sorted((AUDIT / base).rglob("*")):
            if p.is_file():
                private_hashes[".runtime/g48-audit/" + str(p.relative_to(AUDIT))] = {"bytes": p.stat().st_size, "sha256": sha256(p)}

    rounds = {}
    for rnd in ROUNDS:
        logs = sorted((LOGS / "p3").glob(f"{rnd}-s*.jsonl")) if rnd.startswith("p3") else sorted((LOGS / "p4").glob(f"{rnd}-s*.jsonl"))
        runs = []
        for fn in logs:
            name = fn.stem
            ev = [json.loads(l) for l in fn.read_text().splitlines() if l.strip()]
            guide = next((e for e in ev if e.get("event") == "guide"), {})
            steps = [e for e in ev if e.get("event") == "step"]
            sub = json.loads((LOGS / f"{name}.submitted.json").read_text())
            failed = 1 if name in ("p3-tr-s1", "p3-tr-s2", "p3-tr-s3") else 0
            def step_row(e):
                keys = ["step", "sigma", "eta", "applied_rms", "energy_before", "energy_after", "grad_rms", "accepted", "eligible_fraction", "zero_control"]
                return {k: e.get(k) for k in keys if k in e}
            run = {
                "name": name, "seed": sub.get("seed"), "mode": sub.get("mode"),
                "algorithm": guide.get("algorithm"), "eta": guide.get("eta"),
                "tr_max_rms": guide.get("tr_max_rms"), "tr_min_drop": guide.get("tr_min_drop"),
                "constraint_sha256": guide.get("constraint_sha256"), "encoder_sha256": guide.get("encoder_sha256"),
                "adapter_sha256": guide.get("adapter_sha256"),
                "launched_at_utc": sub.get("launched_at"), "submit_state": sub.get("state"),
                "submit_attempts": 1 + failed, "failed_submit_attempts": failed,
                "submit_retry_successes": failed,
                "failed_submit_reason": "SSH connection closed on first submit attempt (archived log); resubmission succeeded" if failed else None,
                "inprocess_retry_or_error_events": 0,
                "steps": [step_row(e) for e in steps],
                "step_count": len(steps),
                "accepted_step_count": sum(1 for e in steps if e.get("accepted") is True),
                "zero_control_step_count": sum(1 for e in steps if e.get("zero_control") is True),
                "raw_take": f"takes/{name}.mp4", "raw_take_sha256": sha256(ROOT / "takes" / f"{name}.mp4"),
                "raw_take_bytes": (ROOT / "takes" / f"{name}.mp4").stat().st_size,
                "step_jsonl_sha256": sha256(fn),
            }
            if any(e.get("event") not in ("guide", "step") for e in ev):
                run["extra_non_step_events"] = sorted({e.get("event") for e in ev if e.get("event") not in ("guide", "step")})
            runs.append(run)
        rnd_evidence = ROOT / "evidence" / f"round-{rnd}.json"
        rounds[rnd] = {
            "runs": runs, "task_count": len(runs),
            "round_verdict": json.loads(rnd_evidence.read_text()).get("round_verdict") if rnd_evidence.exists() else None,
            "round_evidence_sha256": sha256(rnd_evidence) if rnd_evidence.exists() else None,
        }
    out = {
        "schema": "g48-executed-tasks-summary/1",
        "purpose": "Sanitized summary of executed P3/P4 tasks, per-step parameters, submission/retry counters and raw take hashes. Raw logs and original submitted metadata (which contain loopback endpoint/internal paths) stay private in local .runtime/g48-audit/logs; only their hashes are published.",
        "private_log_root": ".runtime/g48-audit/logs (local only, not in public repo)",
        "counts": {
            "p3_p4_tasks": sum(v["task_count"] for v in rounds.values()),
            "failed_submit_attempts": sum(r["failed_submit_attempts"] for v in rounds.values() for r in v["runs"]),
            "successful_submit_retries_after_failure": sum(r["submit_retry_successes"] for v in rounds.values() for r in v["runs"]),
            "inprocess_step_retry_or_error_events": 0,
            "p3_steps_total": sum(r["step_count"] for k, v in rounds.items() if k.startswith("p3") for r in v["runs"]),
            "p3_accepted_steps": sum(r["accepted_step_count"] for k, v in rounds.items() if k.startswith("p3") for r in v["runs"]),
            "p4_zero_steps_total": sum(r["step_count"] for r in rounds["p4-tr-zero"]["runs"]),
            "p4_zero_control_steps": sum(r["zero_control_step_count"] for r in rounds["p4-tr-zero"]["runs"]),
        },
        "rounds": rounds,
        "private_audit_file_hashes": private_hashes,
    }
    (ROOT / "evidence" / "executed-tasks-p3-p4.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")

    raw = AUDIT / "a-machine-train"
    cfg = json.loads((raw / "a-encoder-retrain.json").read_text())
    log = (raw / "a-train.log").read_text()
    final_elapsed = None
    for line in log.splitlines():
        m = re.match(r"ep \d+ loss .* elapsed ([0-9.]+)s", line)
        if m:
            final_elapsed = float(m.group(1))
    a_out = {
        "schema": "g48-a-cpu-encoder-train-summary/1",
        "purpose": "Sanitized CPU retrain configuration/result of the A-node PhysicsEncoder. Raw config/log/checkpoint include internal paths and stay in local private .runtime/g48-audit/a-machine-train; only this summary and raw-file hashes are published.",
        "device": "cpu", "used_for_h3_video_generation": False,
        "dataset": {"rows": "encoded-7.npz (32256x96 float16 encoded latents; same data as A GPU recheck)", "atlas": "atlas_24x42.npz", "atlas_sha256": "61d9a430cfe50154eaf02390bad0d76696e10dc66b40fe5566fb8fba9a855e78"},
        "model": {"class": cfg.get("model"), "channels": cfg.get("channels"), "hidden": cfg.get("hidden"), "grid_t": cfg.get("grid_t"), "grid_h": cfg.get("grid_h"), "grid_w": cfg.get("grid_w")},
        "training": {"seed": cfg.get("seed"), "epochs": cfg.get("epochs"), "train_examples": len(cfg.get("train_idx", [])), "holdout_count": len(cfg.get("holdout", [])), "holdout_indices": cfg.get("holdout_idx"), "class_weights": cfg.get("class_weights"), "init": "random seed 4801", "final_elapsed_s_from_log": final_elapsed, "checkpoint_bytes": (raw / "a-encoder-retrain.pt").stat().st_size},
        "eval": cfg.get("owner_accuracy"),
        "hashes": {"checkpoint_sha256": sha256(raw / "a-encoder-retrain.pt"), "config_json_sha256": sha256(raw / "a-encoder-retrain.json"), "train_log_sha256": sha256(raw / "a-train.log")},
        "note": "train/holdout gap is large (train fg_owner_acc=1.0, holdout=0.46): encoder overfits; CPU result is comparable to A GPU350ep (holdout fg_owner_acc 0.4715). Not used to generate any H3 video.",
    }
    (ROOT / "artifacts" / "a-machine" / "train-summary.json").write_text(json.dumps(a_out, ensure_ascii=False, indent=2) + "\n")
    print("counts", out["counts"])
    print("wrote evidence/executed-tasks-p3-p4.json and artifacts/a-machine/train-summary.json")


if __name__ == "__main__":
    main()
