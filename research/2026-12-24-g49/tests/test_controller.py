#!/usr/bin/env python3
"""Unit tests for the G49 re-entrant controller (no network / no generation)."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

G49_REAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(G49_REAL / "controller"))
import loop as C  # noqa: E402


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def make_env(tmp: Path):
    g49 = tmp / "g49"
    for d in ["h3", "tools", "inputs", "artifacts", "controller/rounds", "evidence", "media", "takes", "review"]:
        (g49 / d).mkdir(parents=True, exist_ok=True)
    for rel in [
        "h3/qwerty_guidance.py", "h3/sitecustomize.py", "h3/launch.sh", "h3/run49.sh",
        "tools/evaluate.py", "tools/geometry_maps.py", "inputs/prompt.txt",
        "inputs/hero.png", "inputs/end.png", "artifacts/warp-correct.npz",
        "artifacts/warp-reversed.npz", "README.md",
    ]:
        shutil.copy2(G49_REAL / rel, g49 / rel)
    # 9 unique 96-frame videos with no orange pixels
    colors = ["gray", "red", "green", "blue", "yellow", "cyan", "magenta", "white", "black"]
    for i, col in enumerate(colors, 1):
        name = f"g1-zero-s{i}"
    # names are assigned by test helper per task
    c = C.Controller(g49=g49, root=tmp)
    plan_common = c.make_plan("g1", "test-v1", "fixture")
    return g49, c, plan_common


def make_video(path: Path, color: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(
        [
            "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
            f"color=c={color}:s=1344x624:r=24", "-frames:v", "96",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", str(path),
        ],
        capture_output=True, text=True, timeout=60,
    )
    if r.returncode != 0:
        raise RuntimeError(r.stderr)


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="g49test-"))
        self.g49, self.c, _ = make_env(self.tmp)
        self.priv = self.tmp / ".runtime/g49"
        (self.priv / "collect").mkdir(parents=True, exist_ok=True)
        (self.priv / "assign").mkdir(parents=True, exist_ok=True)
        self.plan = self.c.make_plan("g1", "test-v1", "fixture")
        C.write_json(self.c.plan_path("g1"), self.plan)
        st = self.c.load_state()
        st["generations"]["g1"] = {"plan": "g1-plan.json", "plan_sha256": self.plan["plan_sha256"], "tasks": {t["name"]: {"status": "planned"} for t in self.plan["tasks"]}}
        self.c.save_state(st)
        # fake submit/collect commands under tmp
        self.submit_script = self.tmp / "submit.sh"
        self.submit_script.write_text(
            "#!/bin/bash\n"
            "set -e\n"
            "n=${G49_TASK_NAME}\n"
            "if [ -e \"$PWD/submitted-$n\" ]; then echo EXISTS-$n; exit 3; fi\n"
            "touch \"$PWD/submitted-$n\"\n"
            "if [ -e \"$PWD/force_unknown\" ]; then echo ERR; exit 1; fi\n"
            "echo LAUNCHED-$n\n"
        )
        self.submit_script.chmod(0o755)
        self.collect_script = self.tmp / "collect.sh"
        self.collect_script.write_text(
            "#!/bin/bash\n"
            "set -e\n"
            "n=${G49_TASK_NAME}\n"
            "python3 \"$PWD/mkcollect.py\" \"$n\"\n"
        )
        self.collect_script.chmod(0o755)
        (self.tmp / "mkcollect.py").write_text(
            "import hashlib,json,sys\n"
            "import os\n"
            "from pathlib import Path\n"
            "n=sys.argv[1]\n"
            "take=Path('g49/takes')/f'{n}.mp4'\n"
            "if not take.exists(): raise SystemExit('missing take')\n"
            "sha=hashlib.sha256(take.read_bytes()).hexdigest()\n"
            "remote='bad-' + sha if os.environ.get('G49_FAKE_BAD_SHA') else sha\n"
            "meta={'name':n,'gen':'g1','node_label':'T','video_sha256':sha,'remote_sha256':remote,'bytes':take.stat().st_size,'done':True,'remote_code':0,'receipt':True,'receipt_sha256':'x','qwerty_log_sha256':None,'clock':[1,2]}\n"
            "out=Path('.runtime/g49/collect')/f'{n}.json'\n"
            "out.parent.mkdir(parents=True,exist_ok=True)\n"
            "out.write_text(json.dumps(meta))\n"
        )
        os.environ["G49_SUBMIT_CMD"] = f"bash {self.submit_script}"
        os.environ["G49_COLLECT_CMD"] = f"bash {self.collect_script}"

    def tearDown(self):
        os.environ.pop("G49_SUBMIT_CMD", None)
        os.environ.pop("G49_COLLECT_CMD", None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _submit(self, name):
        ns = type("NS", (), {"gen": "g1", "name": name})()
        return self.c.cmd_submit(ns)

    def _collect(self, name, allow_unknown=False):
        ns = type("NS", (), {"gen": "g1", "name": name, "allow_unknown": allow_unknown})()
        return self.c.cmd_collect(ns)

    def test_duplicate_submit_refused_and_unknown_not_resubmitted(self):
        name = self.plan["tasks"][0]["name"]
        self.assertEqual(self._submit(name), 0)
        self.assertEqual(self._submit(name), 3)
        st = self.c.load_state()
        self.assertEqual(st["generations"]["g1"]["tasks"][name]["status"], "submitted")
        # unknown launch is not auto-retried
        (self.tmp / "force_unknown").write_text("1")
        name2 = self.plan["tasks"][1]["name"]
        self.assertEqual(self._submit(name2), 3)
        self.assertEqual(self._submit(name2), 3)
        st = self.c.load_state()
        self.assertEqual(st["generations"]["g1"]["tasks"][name2]["status"], "launch_unknown")

    def test_collect_verifies_sha_and_rejects_duplicate(self):
        name1, name2 = self.plan["tasks"][0]["name"], self.plan["tasks"][1]["name"]
        self._submit(name1)
        make_video(self.g49 / "takes" / f"{name1}.mp4", "gray")
        self.assertEqual(self._collect(name1), 0)
        st = self.c.load_state()
        self.assertEqual(st["generations"]["g1"]["tasks"][name1]["status"], "collected")
        # duplicate video bytes across two tasks is refused
        self._submit(name2)
        shutil.copy2(self.g49 / "takes" / f"{name1}.mp4", self.g49 / "takes" / f"{name2}.mp4")
        rc = self._collect(name2)
        self.assertEqual(rc, 1)
        st = self.c.load_state()
        self.assertEqual(st["generations"]["g1"]["tasks"][name2]["status"], "duplicate")

    def test_collect_rejects_sha_mismatch(self):
        name = self.plan["tasks"][0]["name"]
        self._submit(name)
        make_video(self.g49 / "takes" / f"{name}.mp4", "gray")
        os.environ["G49_FAKE_BAD_SHA"] = "1"
        self.assertEqual(self._collect(name), 1)
        os.environ.pop("G49_FAKE_BAD_SHA", None)
        st = self.c.load_state()
        self.assertIn("remote_sha_mismatch", st["generations"]["g1"]["tasks"][name]["collect_problems"])

    def _prepare_all_collected(self, colors):
        tasks = self.plan["tasks"]
        for t, col in zip(tasks, colors):
            n = t["name"]
            self._submit(n)
            make_video(self.g49 / "takes" / f"{n}.mp4", col)
            make_video(self.g49 / "media" / f"{n}-96.mp4", col)
            self.assertEqual(self._collect(n), 0)

    def _make_review(self, fail_fields=None, low_conf=False, physical_for_reversed=False):
        fail_fields = fail_fields or {}
        tasks = self.plan["tasks"]
        blind = {t["name"]: f"b{i:02d}" for i, t in enumerate(tasks, 1)}
        review = {}
        evdir = self.g49 / "review"
        for i, t in enumerate(tasks, 1):
            bid = blind[t["name"]]
            arm = t["arm"]
            direction = {"correct": "clockwise", "reversed": "counterclockwise", "zero": "clockwise"}[arm]
            conf = "low" if low_conf else "high"
            fields = {
                "single_vehicle_single_vault": "pass",
                "single_handwheel": "pass",
                "roll_direction_matches_geometry": "pass" if (arm == "correct" or physical_for_reversed) else ("fail" if arm == "reversed" else "pass"),
                "roof_contact_timing": "pass",
            }
            fields.update(fail_fields.get(t["name"], {}))
            evp = evdir / f"{bid}-roll.json"
            evp.write_text(json.dumps({"direction": direction, "confidence": conf, "alpha_delta_deg": 90 if direction == "clockwise" else -90}))
            rec = {
                "reviewer": "fixture agent", "reviewer_type": "agent", "confidence": "high",
                **fields,
                "photographic_appearance_preserved": "pass",
                "signed_roll_visual": direction,
                "signed_roll_confidence": conf,
                "condition_direction_matches": "pass",
                "signed_roll_evidence_file": f"review/{bid}-roll.json",
            }
            review[bid] = rec
        rp = self.g49 / "review/g1-review.json"
        bp = self.priv / "blind-g1.json"
        rp.write_text(json.dumps(review, ensure_ascii=False, indent=2))
        bp.write_text(json.dumps(blind, ensure_ascii=False))
        return rp, bp

    def test_review_check_accepts_well_formed_and_rejects_bad_values(self):
        colors = ["gray", "red", "green", "blue", "yellow", "cyan", "magenta", "white", "silver"]
        self._prepare_all_collected(colors)
        rp, bp = self._make_review()
        ns = type("NS", (), {"gen": "g1", "review": str(rp), "blind_map": str(bp)})()
        self.assertEqual(self.c.cmd_review_check(ns), 0)
        ev = json.loads((self.g49 / "evidence/g1-round.json").read_text())
        self.assertTrue(ev["control_claim_supported"])
        self.assertEqual(ev["verdict"], "CONTROL_SUPPORTED")
        # string boolean is rejected by evaluator/controller
        data = json.loads(rp.read_text())
        k0 = next(iter(data))
        data[k0]["single_handwheel"] = "true"
        rp.write_text(json.dumps(data))
        self.assertEqual(self.c.cmd_review_check(ns), 2)
        # low confidence rejects support
        self._make_review(low_conf=True)
        rc = self.c.cmd_review_check(ns)
        self.assertEqual(rc, 1)

    def test_review_check_failed_arm_and_revise(self):
        colors = ["gray", "red", "green", "blue", "yellow", "cyan", "magenta", "white", "silver"]
        self._prepare_all_collected(colors)
        # make first correct seed fail handwheel
        first_correct = next(t["name"] for t in self.plan["tasks"] if t["arm"] == "correct")
        rp, bp = self._make_review(fail_fields={first_correct: {"single_handwheel": "fail"}})
        ns = type("NS", (), {"gen": "g1", "review": str(rp), "blind_map": str(bp)})()
        self.assertEqual(self.c.cmd_review_check(ns), 1)
        ev = json.loads((self.g49 / "evidence/g1-round.json").read_text())
        self.assertIn("single_handwheel", ev["failure_keys"])
        self.assertFalse(ev["control_claim_supported"])
        # revise requires real code change
        rule = {
            "schema": "g49-rule-pack/1", "from_gen": "g1", "to_gen": "g2",
            "failure_keys_matched_all": ["single_handwheel"],
            "hypothesis_id": "H-test", "hypothesis": "pytest hypothesis",
            "algorithm": "v2-test", "changes": ["test change"],
            "claimed_success": False, "version": 2, "require_code_change": True,
        }
        rpath = self.g49 / "controller/rule_packs/test.json"
        rpath.parent.mkdir(exist_ok=True)
        rpath.write_text(json.dumps(rule))
        rns = type("NS", (), {"gen": "g1", "rule": str(rpath)})()
        self.assertEqual(self.c.cmd_revise(rns), 2)
        # simulate an actual algorithm code change
        p = self.g49 / "h3/qwerty_guidance.py"
        p.write_text(p.read_text() + "\n# v2 test change\n")
        self.assertEqual(self.c.cmd_revise(rns), 0)
        pol = json.loads((self.g49 / "controller/policy-v2.json").read_text())
        self.assertEqual(pol["status"], "pending_validation")
        self.assertFalse(pol["claimed_success"])
        # claimed success rule is refused
        rule["claimed_success"] = True
        rpath.write_text(json.dumps(rule))
        self.assertEqual(self.c.cmd_revise(rns), 2)


if __name__ == "__main__":
    unittest.main()
