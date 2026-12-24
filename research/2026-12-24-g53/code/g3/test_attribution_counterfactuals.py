#!/usr/bin/env python3
"""Regression assertions over the published exact recomputation of real G3 traces/weights.
Run: python3 -m unittest discover -s research/2026-12-24-g53/code/g3 -p 'test_attribution*.py'
These check arithmetic/identity of the audit; they are NOT new generations or visual acceptance.
"""
import json, unittest
from pathlib import Path
P = Path(__file__).resolve().parents[2] / 'evidence/g3/attribution-counterfactual-audit.json'
class G3Counterfactuals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads(P.read_text())['seeds']
    def test_all_seeds_actual_force_matches_runtime_log(self):
        for s in '123':
            self.assertLessEqual(self.d[s]['check_vs_actual_log_max_abs_l2_error'], 1e-5)
    def test_corners_are_disjoint_and_energy_additive(self):
        for s in '123':
            r = self.d[s]; self.assertEqual(sum(v['assigned_rows'] for v in r['per_corner'].values()), r['weight_rows'])
            self.assertAlmostEqual(sum(v['force_energy'] for v in r['per_corner'].values()), r['variants']['original']['squared_energy'], delta=0.002)
            self.assertAlmostEqual(sum(v['force_energy_share_fraction'] for v in r['per_corner'].values()), 1.0, places=5)
    def test_c3_zero_marginal_every_seed(self):
        for s in '123':
            c = self.d[s]['per_corner']['3']; self.assertEqual(c['assigned_rows'], 0); self.assertEqual(c['force_energy'], 0.0); self.assertEqual(c['ablated_l2_sum_over_steps'], self.d[s]['variants']['original']['l2_sum_over_steps'])
    def test_c0_c1_c2_positive_input_force_every_seed(self):
        for s in '123':
            for c in '012':
                v = self.d[s]['per_corner'][c]; self.assertGreater(v['assigned_rows'], 0); self.assertGreater(v['force_energy'], 0.0); self.assertGreater(v['original_minus_ablated_squared_energy'], 0.0)
    def test_contact_history_off_has_zero_real_weight_rows(self):
        for s in '123':
            v = self.d[s]['variants']['contact_history_off']; self.assertEqual(v['delta_rows_vs_original'],0); self.assertEqual(v['l2_sum_difference_vs_original'],0.0); self.assertEqual(v['changed_rows'],[])
    def test_old_damage_protection_overlap_zero_without_fabrication(self):
        for s in '123':
            v = self.d[s]['variants']['old_damage_protection_off']; self.assertEqual(v['protected_overlap_with_registered_v6_rows'],0); self.assertEqual(v['protected_overlap_with_final_weights'],0); self.assertEqual(v['delta_rows_vs_original'],0); self.assertEqual(v['force_delta_l2'],0.0)
if __name__ == '__main__': unittest.main()
