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

    def test_next_uses_actual_failure_keys(self):
        st = {"rounds": {"gx": {"verdict": "REJECTED", "failed_gates": ["vault_handwheel_unique"]}}, "last_round": "gx"}
        rules = [x["rule"] for x in L.proposals(st, self.policy)]
        self.assertIn("vault_handwheel_unique", rules)
        self.assertNotIn("no_unsourced_glow", rules)
        self.assertNotIn("beats_zero_update_ablation", rules)

if __name__ == "__main__":
    unittest.main()
