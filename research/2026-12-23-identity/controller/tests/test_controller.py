import copy, json, sys, tempfile, unittest, hashlib
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import loop as L
from gate import classify

def load_obs(name):
    return json.loads((HERE / "evidence" / f"obs-{name}.json").read_text())

def load_rev_file(obs, idx=0):
    return json.loads((Path(L.ROOT) / obs["reviews"][idx]["path"]).read_text())

def temp_write(obj):
    f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False); json.dump(obj, f); f.close(); return Path(f.name)

class T(unittest.TestCase):
    def setUp(self):
        self.policy = json.loads((HERE / "policy.json").read_text())

    def test_string_false_is_not_truthiness(self):
        obs = load_obs("g001"); rv = load_rev_file(obs)
        rv["per_seed"]["5"]["vault_handwheel_unique"] = "false"
        p = temp_write(rv); obs["reviews"][0] = {"path": str(p), "sha256": L.sha(p)}
        with self.assertRaises(L.EvidenceError): L.adjudicate(obs, self.policy)

    def test_tampered_video_hash_rejected(self):
        obs = load_obs("g001"); obs["videos"][0]["sha256"] = "0" * 64
        with self.assertRaises(L.EvidenceError): L.adjudicate(obs, self.policy)

    def test_unknown_review_does_not_pass(self):
        obs = load_obs("g001"); obs["reviews"] = []
        rec = L.adjudicate(obs, self.policy)
        self.assertEqual(rec["verdict"], "REJECTED")
        self.assertIn("timing_within_tolerance:seed3", rec["unverified"])
        self.assertFalse(rec["all_seed_AND"]["vault_handwheel_unique"])

    def test_strong_total_cannot_hide_single_seed_regression(self):
        obs = load_obs("g001")
        # synthetic probe with all auto gates good except one seed's measured gain
        pr = json.loads((Path(L.ROOT) / obs["probe"]["path"]).read_text())
        for s in ("3", "4", "5"):
            pr["measurements"][s]["gain_vs_bare_px"] = 3.0
            pr["measurements"][s]["late_orange_max_px"] = 1
        pr["measurements"]["5"]["gain_vs_bare_px"] = 0.05
        pp = temp_write(pr); obs["probe"] = {"path": str(pp), "sha256": L.sha(pp)}
        # all review flags true, bound to same videos
        rv = load_rev_file(obs)
        for s in rv["per_seed"]:
            rv["per_seed"][s] = {"identity_unique_car_vault": True, "vault_handwheel_unique": True,
                                 "flip_direction_and_roof_chassis_visibility_correct": True, "timing_within_tolerance": True}
        rp = temp_write(rv); obs["reviews"][0] = {"path": str(rp), "sha256": L.sha(rp)}
        rec = L.adjudicate(obs, self.policy)
        self.assertEqual(rec["verdict"], "REJECTED")  # also missing code gate for g001
        self.assertEqual(rec["failed_gates"], ["beats_zero_update_ablation"])
        self.assertTrue(rec["per_seed"]["3"]["gates"]["beats_zero_update_ablation"])
        self.assertTrue(rec["per_seed"]["4"]["gates"]["beats_zero_update_ablation"])
        self.assertFalse(rec["per_seed"]["5"]["gates"]["beats_zero_update_ablation"])

    def test_missing_measurement_is_unknown_not_pass(self):
        obs = load_obs("g001")
        pr = json.loads((Path(L.ROOT) / obs["probe"]["path"]).read_text())
        del pr["measurements"]["5"]["gain_vs_bare_px"]; del pr["measurements"]["5"]["late_orange_max_px"]
        pp = temp_write(pr); obs["probe"] = {"path": str(pp), "sha256": L.sha(pp)}
        rec = L.adjudicate(obs, self.policy)
        self.assertFalse(rec["per_seed"]["5"]["gates"]["beats_zero_update_ablation"])
        self.assertFalse(rec["per_seed"]["5"]["gates"]["no_unsourced_glow"])

    def test_ablation_kind_never_accepted(self):
        rec = L.adjudicate(load_obs("g002"), self.policy)
        self.assertEqual(rec["verdict"], "ABLATION_ONLY_NOT_FOR_PROMOTION")
        self.assertFalse(rec["code_gate"]["passed"])  # strength-only gate is rejected

    def test_code_gate_distinguishes_tuning_from_mechanism(self):
        a = classify(str(HERE.parent / "g001/constraint.py"), str(HERE.parent / "g002/constraint.py"))
        b = classify(str(HERE.parent / "g002/constraint.py"), str(HERE.parent / "g003/constraint.py"))
        self.assertEqual(a["verdict"], "REJECT_TUNING_ONLY"); self.assertEqual(b["verdict"], "PASS_MECHANISM_DIFF")

    def test_policy_is_revised_by_evidence_and_changes_next(self):
        pol = copy.deepcopy(self.policy)
        for r in pol["rules"]:
            if r.get("id") == "counterfactual-control-v2": r.pop("added_version", None)
        pol["rules"] = [r for r in pol["rules"] if r.get("id") != "counterfactual-control-v2"]
        st = {"rounds": {}, "last_round": "gtest"}; st["rounds"]["gtest"] = L.adjudicate(load_obs("g001"), pol); st["rounds"]["gtest"]["round"] = "gtest"
        before = L.proposals(st, pol); v0 = pol["version"]
        self.assertTrue(L.revise_policy(pol, st["rounds"]["gtest"]))
        self.assertGreater(pol["version"], v0)
        after = L.proposals(st, pol)
        self.assertNotEqual(before, after)
        self.assertIn("counterfactual-control-v2", [x["rule"] for x in after])
        # counterexample: a round that fails only orientation must NOT trigger the control rule
        pol2 = copy.deepcopy(self.policy)
        rec = {"round": "gx", "failed_gates": ["flip_direction_and_roof_chassis_visibility_correct"],
               "per_seed": {s: {"measurements": {"gain_vs_bare_px": 2.0}} for s in ("3", "4", "5")}}
        self.assertFalse(L.revise_policy(pol2, rec)); self.assertEqual(pol2["version"], self.policy["version"])

    def test_first_seed_frames_do_not_cover_later_seed(self):
        obs = load_obs("g001")
        pr = json.loads((Path(L.ROOT) / obs["probe"]["path"]).read_text())
        pr["videos"][1]["frames"] = 95; pr["videos"][1]["decoded_frames"] = 95
        pp = temp_write(pr); obs["probe"] = {"path": str(pp), "sha256": L.sha(pp)}
        rec = L.adjudicate(obs, self.policy)
        self.assertTrue(rec["per_seed"]["3"]["gates"]["frames_96"])
        self.assertFalse(rec["per_seed"]["4"]["gates"]["frames_96"])

    def test_incomplete_probe_video_list_rejected(self):
        obs = load_obs("g001")
        pr = json.loads((Path(L.ROOT) / obs["probe"]["path"]).read_text())
        pr["videos"] = pr["videos"][:2]
        pp = temp_write(pr); obs["probe"] = {"path": str(pp), "sha256": L.sha(pp)}
        with self.assertRaises(L.EvidenceError): L.adjudicate(obs, self.policy)

    def test_probe_seed_mismatch_rejected(self):
        obs = load_obs("g001")
        pr = json.loads((Path(L.ROOT) / obs["probe"]["path"]).read_text())
        pr["videos"][2]["seed"] = 9653171
        pp = temp_write(pr); obs["probe"] = {"path": str(pp), "sha256": L.sha(pp)}
        with self.assertRaises(L.EvidenceError): L.adjudicate(obs, self.policy)

    def test_low_orange_cannot_override_explicit_review_veto(self):
        obs = load_obs("g001")
        pr = json.loads((Path(L.ROOT) / obs["probe"]["path"]).read_text())
        for s in ("3", "4", "5"):
            pr["measurements"][s]["late_orange_max_px"] = 0
        pp = temp_write(pr); obs["probe"] = {"path": str(pp), "sha256": L.sha(pp)}
        rv = load_rev_file(obs)
        rv["per_seed"]["5"]["no_unsourced_glow"] = False
        rvp = temp_write(rv); obs["reviews"][0] = {"path": str(rvp), "sha256": L.sha(rvp)}
        rec = L.adjudicate(obs, self.policy)
        self.assertFalse(rec["per_seed"]["5"]["gates"]["no_unsourced_glow"])

    def test_mechanism_requires_real_code_artifact(self):
        obs = load_obs("g003")
        obs.pop("constraint_path", None); obs.pop("constraint_sha256", None)
        with self.assertRaises(L.EvidenceError): L.adjudicate(obs, self.policy)
        obs2 = load_obs("g003"); obs2["constraint_sha256"] = "0" * 64
        with self.assertRaises(L.EvidenceError): L.adjudicate(obs2, self.policy)

    def test_probe_files_have_no_absolute_local_paths(self):
        for f in (HERE / "evidence").glob("probe-*.json"):
            t = f.read_text()
            self.assertNotIn("/Users/", t, str(f)); self.assertNotIn("/mnt/", t, str(f))
            self.assertFalse(Path(json.loads(t)["reference"]["path"]).is_absolute())

    def test_receipts_and_published_evidence_have_no_internal_absolute_paths(self):
        roots = list(Path(L.ROOT).glob("research/2026-12-23-identity/*/outputs/*.receipt.txt"))
        self.assertGreaterEqual(len(roots), 12)
        files = roots + list((HERE / "evidence").glob("probe-*.json")) + list((HERE / "reviews").glob("*.json")) + list((HERE / "evidence").glob("obs-*.json"))
        for f in files:
            t = f.read_text(errors="replace")
            for bad in ("/Users/", "/mnt/", "sfs_turbo"):
                self.assertNotIn(bad, t, str(f))

    def test_sanitize_redacts_receipt_but_keeps_short_summary(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("san", HERE / "sanitize.py"); san = importlib.util.module_from_spec(spec); spec.loader.exec_module(san)
        out = san.redact('Video job: abc-123\nTraceback: File "/mnt/sfs_turbo/export/secret/client.py", RuntimeError: {"status": "failed", "model": "MiniMaxAI/MiniMax-H3", "progress": 99, "size": "1344x768", "seconds": "4.45", "url": "https://secret"}\n')
        self.assertIn("Video job: abc-123", out); self.assertIn("reported_status=failed", out); self.assertIn("model=MiniMaxAI/MiniMax-H3", out)
        self.assertNotIn("/mnt/", out); self.assertNotIn("https://", out); self.assertNotIn("secret", out)

    def test_g003_measured_gain_does_not_hide_review_veto(self):
        rec = L.adjudicate(load_obs("g003"), self.policy)
        self.assertEqual(rec["verdict"], "REJECTED")
        self.assertTrue(rec["per_seed"]["4"]["gates"]["beats_zero_update_ablation"])
        self.assertFalse(rec["per_seed"]["4"]["gates"]["vault_handwheel_unique"])
        self.assertFalse(rec["per_seed"]["5"]["gates"]["no_unsourced_glow"])

    def test_g004_proxy_gain_cannot_hide_review_veto(self):
        obs = load_obs("g004")
        rec = L.adjudicate(obs, self.policy)
        self.assertEqual(rec["verdict"], "REJECTED")
        self.assertTrue(rec["per_seed"]["3"]["gates"]["beats_zero_update_ablation"])
        self.assertTrue(rec["per_seed"]["3"]["gates"]["no_unsourced_glow"])
        self.assertFalse(rec["per_seed"]["3"]["gates"]["identity_unique_car_vault"])
        self.assertFalse(rec["per_seed"]["4"]["gates"]["vault_handwheel_unique"])
        self.assertFalse(rec["per_seed"]["5"]["gates"]["flip_direction_and_roof_chassis_visibility_correct"])

    def test_high_gain_ghosting_revises_policy_and_next_hypothesis(self):
        obs = load_obs("g004")
        st = {"last_round": "g004", "rounds": {"g004": L.adjudicate(obs, self.policy)}}
        pol = json.loads(json.dumps(self.policy))
        # isolate a pre-g004 (v4) policy: drop v5 log/rule so the test also runs after g004 was recorded
        pol["version"] = 4
        pol["rules"] = [r for r in pol["rules"] if r.get("id") != "visual-fidelity-v5"]
        pol["revision_log"] = [r for r in pol["revision_log"] if r.get("version", 0) < 5]
        self.assertTrue(L.revise_policy(pol, st["rounds"]["g004"]))
        self.assertEqual(pol["version"], 5)
        na = L.next_action(st, pol)
        self.assertEqual(na["actions"][0]["rule"], "visual-fidelity-v5")
        self.assertIn("Retire reference-latent pull", na["actions"][0]["proposal"])
        self.assertTrue(any("retire-LSRA guidance" in a["proposal"] for a in na["actions"][1:]))
        # idempotent: same round/appended revision does not re-bump
        self.assertFalse(L.revise_policy(pol, st["rounds"]["g004"]))
        # counterexample: g003 small gain (1.5 px) must NOT trigger the high-gain retire rule
        pol3 = json.loads(json.dumps(self.policy)); pol3["version"] = 4
        pol3["rules"] = [r for r in pol3["rules"] if r.get("id") != "visual-fidelity-v5"]
        pol3["revision_log"] = [r for r in pol3["revision_log"] if r.get("version", 0) < 5]
        st3 = {"rounds": {"g003": L.adjudicate(load_obs("g003"), pol3)}}
        self.assertFalse(L.revise_policy(pol3, st3["rounds"]["g003"]))
        self.assertFalse(any(r.get("id") == "visual-fidelity-v5" for r in pol3["rules"]))

    def test_equivalent_failure_revises_strategy_not_another_rule(self):
        obs = load_obs("g005"); rec = L.adjudicate(obs, self.policy)
        self.assertEqual(rec["verdict"], "REJECTED")
        pol = json.loads(json.dumps(self.policy)); pol["version"] = 5
        pol["rules"] = [r for r in pol["rules"] if r.get("added_version", 0) < 6]
        pol["revision_log"] = [r for r in pol["revision_log"] if r.get("version", 0) < 6]
        self.assertEqual(L._equivalent_mechanism_revision(pol, rec)["round"], "g003")
        self.assertTrue(L.revise_policy(pol, rec)); self.assertEqual(pol["version"], 6)
        trig = pol["revision_log"][-1]["trigger"]
        self.assertIn("equivalent_failure_vs_g003", trig)
        self.assertFalse(any(r.get("id") == "late-glow-v6" for r in pol["rules"]))
        self.assertTrue(any(r.get("id") == "research-strategy-v6" for r in pol["rules"]))
        st = {"rounds": {"g005": rec}, "last_round": "g005"}
        na = L.next_action(st, pol); self.assertTrue(na["actions"][0].get("directive"))
        self.assertIn("FREEZE", na["actions"][0]["proposal"]); self.assertIn("STOP the homogeneous LRAG", na["actions"][0]["proposal"])
        self.assertFalse(L.revise_policy(pol, rec))  # idempotent
        # counterexample 1: g004 high-gain ghosting is a different signal, not an equivalent failure
        pol4 = json.loads(json.dumps(self.policy)); pol4["version"] = 4
        pol4["rules"] = [r for r in pol4["rules"] if r.get("added_version", 0) < 5]
        pol4["revision_log"] = [r for r in pol4["revision_log"] if r.get("version", 0) < 5]
        rec4 = L.adjudicate(load_obs("g004"), pol4)
        self.assertIsNone(L._equivalent_mechanism_revision(pol4, rec4))
        # counterexample 2: same-ish gain but one failed gate differs -> not equivalent
        rec5 = json.loads(json.dumps(rec)); rec5["failed_gates"] = [g for g in rec5["failed_gates"] if g != "timing_within_tolerance"]
        self.assertIsNone(L._equivalent_mechanism_revision(pol, rec5))

    def test_next_uses_actual_failure_keys(self):
        st = {"rounds": {"gx": {"verdict": "REJECTED", "failed_gates": ["vault_handwheel_unique"]}}, "last_round": "gx"}
        rules = [x["rule"] for x in L.proposals(st, self.policy)]
        self.assertIn("vault_handwheel_unique", rules)
        self.assertNotIn("no_unsourced_glow", rules)
        self.assertNotIn("beats_zero_update_ablation", rules)

if __name__ == "__main__":
    unittest.main()
