"""Evidence-driven rule pack tests (real p2b evidence + counterexamples)."""
import copy, json, shutil, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "controller"))
import loop as L

class RulePackTests(unittest.TestCase):
    def setUp(self):
        self.evidence = json.loads((ROOT / "evidence/round-p2b.json").read_text())
        self.policy = json.loads((ROOT / "controller/policy-v2.json").read_text())
        self.pack = json.loads((ROOT / "controller/rule_packs/p2b-mixed-residual.json").read_text())
        self.rule = self.pack["rules"][0]
        self.facts, _ = L.build_facts(self.evidence, self.policy)

    def test_matches_actual_p2b_failure_set(self):
        ok, trace = L.match_rule(self.rule, self.facts, self.facts["failure_keys"])
        self.assertTrue(ok, trace)
        self.assertEqual(self.facts["failure_keys"],
                         ["single_vehicle_single_vault", "single_handwheel", "roof_contact_timing", "late_orange_candidate"])

    def test_counterexample_missing_orange_or_identity_does_not_match(self):
        for drop in ("late_orange_candidate", "single_handwheel", "roof_contact_timing", "single_vehicle_single_vault"):
            f = copy.deepcopy(self.facts)
            f["failure_keys"] = [k for k in f["failure_keys"] if k != drop]
            ok, _ = L.match_rule(self.rule, f, f["failure_keys"])
            self.assertFalse(ok, "rule must not fire when missing %s" % drop)

    def test_counterexample_forward_adapter_family_does_not_match(self):
        f = copy.deepcopy(self.facts)
        f["mechanism"]["family"] = "forward_adapter"
        ok, _ = L.match_rule(self.rule, f, f["failure_keys"])
        self.assertFalse(ok)

    def test_counterexample_strong_encoder_does_not_match(self):
        f = copy.deepcopy(self.facts)
        f["diagnostics"]["encoder"]["holdout_weak"] = False
        ok, _ = L.match_rule(self.rule, f, f["failure_keys"])
        self.assertFalse(ok)

    def test_revise_real_p2b_creates_policy_v3_and_does_not_claim_success(self):
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            (r / "controller" / "rule_packs").mkdir(parents=True)
            (r / "evidence").mkdir(parents=True)
            shutil.copy(ROOT / "controller/policy-v2.json", r / "controller/policy-v2.json")
            shutil.copy(ROOT / "controller/rule_packs/p2b-mixed-residual.json", r / "controller/rule_packs/")
            shutil.copy(ROOT / "evidence/round-p2b.json", r / "evidence/round-p2b.json")
            out = L.revise_round(r, "p2b")
            self.assertEqual(out["decision"], "targeted_hypothesis")
            self.assertEqual(out["rule_id"], "prs-mixed-residual-off-manifold")
            self.assertEqual(out["new_version"], 3)
            self.assertFalse(out["claimed_success"])
            self.assertEqual(out["addresses_failure_keys"], self.facts["failure_keys"])
            pol = json.loads((r / "controller/policy-v3.json").read_text())
            self.assertEqual(pol["lineage"]["parent_version"], 2)
            self.assertIn("prs-mixed-residual-off-manifold", [x["id"] for x in pol["rules"]])
            self.assertEqual(pol["rule_trace"]["rule_source"], "controller/rule_packs/p2b-mixed-residual.json")
            self.assertIsNone(pol["next_round_spec"])
            # counterexample: CPFA evidence with same failure keys must not match the PRS pack
            f = copy.deepcopy(self.facts); f["mechanism"]["family"] = "forward_adapter"
            self.assertFalse(L.match_rule(self.rule, f, f["failure_keys"])[0])

    def test_rule_pack_evidence_hash_is_real_and_policy_binds_pack_hash(self):
        import hashlib
        ev = (ROOT / "evidence/round-p2b.json").read_bytes()
        h = hashlib.sha256(ev).hexdigest()
        self.assertRegex(self.pack["source_evidence_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(self.pack["source_evidence_sha256"], h)
        pack = (ROOT / "controller/rule_packs/p2b-mixed-residual.json").read_bytes()
        pol = json.loads((ROOT / "controller/policy-v3.json").read_text())
        self.assertEqual(pol["lineage"].get("rule_pack_sha256"), hashlib.sha256(pack).hexdigest())
        # And the rule pack sha must be the run-time recorded file, not a placeholder word.
        self.assertNotIn("see evidence", Path(ROOT / "controller/rule_packs/p2b-mixed-residual.json").read_text())

if __name__ == "__main__":
    unittest.main()
