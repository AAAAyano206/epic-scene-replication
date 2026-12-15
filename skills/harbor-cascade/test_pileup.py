"""Regression tests for the portable MuJoCo cascade solver.

Run with: .runtime/impact/physics/bin/python skills/harbor-cascade/test_pileup.py
"""

import unittest

import pileup


class PileupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result, _ = pileup.run()
        cls.summary = pileup.summarize(cls.result)

    def test_stream_contract_and_engine(self):
        self.assertEqual(self.result["engine"], "MuJoCo 3.4.0")
        self.assertEqual(self.result["samples"], 96)
        self.assertEqual(len(self.result["stream"]), round(9.2 * 96) + 1)
        for name in (*pileup.CORE, *(item.name for item in pileup.EXTRAS)):
            self.assertEqual(len(self.result["stream"][0][name]), 20)

    def test_original_roll_is_untouched_before_cascade(self):
        validation = pileup._joint_validation(self.result)
        self.assertLess(validation["maximum_core_position_error_m"], 2e-6)
        self.assertLess(validation["maximum_core_quaternion_component_error"], 5e-7)
        self.assertLess(validation["black_at_4_98_s"]["local_up_axis_world_z"], -0.5)
        self.assertGreaterEqual(self.summary["first_extra_impact_s"], 5.39)

    def test_all_extra_vehicles_enter_contact_chain(self):
        participants = set(self.summary["extra_participants"])
        self.assertTrue({item.name for item in pileup.EXTRAS}.issubset(participants))
        self.assertTrue({"amber", "black"}.issubset(participants))
        # Check the topology, independent of how long a contact lasts.
        pairs = {
            frozenset(e["pair"]) for e in self.result["events"] if e["impulse"] > 1000
        }
        for a, b in (
            ("a1", "amber"),
            ("a1", "a2"),
            ("a0", "b0"),
            ("b0", "black"),
            ("b0", "b1"),
            ("b1", "b2"),
        ):
            self.assertIn(frozenset((a, b)), pairs)
        for event in self.result["events"]:
            for field in ("peak_p", "impulse", "peak_parts", "pair"):
                self.assertIn(field, event)

    def test_deformation_is_permanent_and_stays_in_street(self):
        residuals = [
            value
            for ends in self.result["residual_crush_m"].values()
            for value in ends.values()
        ]
        self.assertGreaterEqual(sum(value > 0.015 for value in residuals), 3)
        self.assertGreater(max(residuals), 0.25)
        self.assertTrue(all(0 <= x <= 0.54 for x in residuals))
        for car in pileup.EXTRAS:
            self.assertGreater(self.result["residual_crush_m"][car.name]["bow"], 0.10)
            self.assertLess(abs(self.result["stream"][480][car.name][13]), 0.002)
        names = (*pileup.CORE, *(item.name for item in pileup.EXTRAS))
        maximum_x = max(
            abs(row[name][0]) for row in self.result["stream"] for name in names
        )
        self.assertLess(maximum_x, 7.0)

    def test_removed_link_weakens_cascade(self):
        extras = tuple(item for item in pileup.EXTRAS if item.name != "a1")
        counter, _ = pileup.run(extras=extras)
        counter_summary = pileup.summarize(counter)
        self.assertLess(
            counter_summary["total_extra_impulse_ns"],
            self.summary["total_extra_impulse_ns"] * 0.75,
        )

        # Multiple taps can replace one long hard impact. Check shared
        # actors' motion, excluding interactions with the deleted SUV itself.
        def onset(data):
            return min(
                e["at"]
                for e in data["events"]
                if set(e["pair"]) == {"amber", "black"} and e["at"] > 5
            )

        self.assertGreater(onset(counter) - onset(self.result), 0.25)
        self.assertGreater(
            abs(counter["stream"][-1]["b2"][1] - self.result["stream"][-1]["b2"][1]), 5
        )

    def test_two_stage_slides_clear_their_own_chassis(self):
        xml, _ = pileup.world()
        for car in pileup.EXTRAS:
            for end in ("bow", "aft"):
                self.assertIn(
                    f'<exclude body1="{car.name}" body2="{car.name}.{end}.outer"/>', xml
                )


if __name__ == "__main__":
    unittest.main()
