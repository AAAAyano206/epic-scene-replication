"""Tests for the non-resident bounded loop entry (state, budget, polling)."""
import importlib.util, json, tempfile, time, unittest, types
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("bounded_loop", HERE / "bounded_loop.py")
bl = importlib.util.module_from_spec(spec); spec.loader.exec_module(bl)


class BoundedLoopTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.dir = Path(self.tmp.name)
        self._old = (bl.STATE, bl.LOCK, bl.QUEUE)
        bl.STATE = self.dir / "loop_state.json"; bl.LOCK = self.dir / "loop_state.lock"; bl.QUEUE = self.dir / "queue"

    def tearDown(self):
        bl.STATE, bl.LOCK, bl.QUEUE = self._old; self.tmp.cleanup()

    def _init(self, rounds=1, hours=0.5):
        a = types.SimpleNamespace(loop_id="t", start_round="g900", parent="g899", max_rounds=rounds, max_hours=hours)
        self.assertEqual(bl.init_state(a), 0)
        return json.loads(bl.STATE.read_text())

    def test_init_is_idempotent_and_state_is_atomic(self):
        st = self._init(); first = bl.STATE.read_text()
        self.assertEqual(bl.init_state(types.SimpleNamespace(loop_id="other", start_round="g1", parent="g0", max_rounds=9, max_hours=9)), 0)
        self.assertEqual(bl.STATE.read_text(), first)
        self.assertEqual(st["current_round"], "g900"); self.assertEqual(st["launched_count"], 0)
        self.assertFalse(bl.STATE.with_suffix(".json.tmp").exists())
        self.assertIn("still_needs_agent", st)

    def test_round_budget_stops_tick_without_side_effects(self):
        st = self._init(rounds=1); st["launched_count"] = 1; bl.save(st)
        called = []
        old = bl.rem; bl.rem = lambda *a, **k: called.append(a) or (1, "", "must not run")
        try:
            out = bl.tick(st)
        finally:
            bl.rem = old
        self.assertEqual(out["status"], "budget_exhausted"); self.assertEqual(called, [])
        self.assertEqual(json.loads(bl.STATE.read_text())["status"], "budget_exhausted")

    def test_wall_budget_is_bounded(self):
        st = self._init(hours=0.5); st["budget"]["deadline"] = time.time() - 1; bl.save(st)
        out = bl.tick(st)
        self.assertEqual(out["status"], "budget_exhausted"); self.assertTrue(out["budget"]["wall_exhausted"])

    def test_poll_parser_handles_queued_and_receipt_only(self):
        old = bl.rem; bl.rem = lambda cmd: (0, "g900-3 7 receipt_only\ng900-4 0 queued\ng900-5 14 sampled\n", "")
        try:
            rc, stats, err = bl.poll_remote(["g900-3", "g900-4", "g900-5"])
        finally:
            bl.rem = old
        self.assertEqual(rc, 0); self.assertEqual(stats["g900-3"], {"guides": 7, "state": "receipt_only"})
        self.assertEqual(stats["g900-4"]["guides"], 0); self.assertEqual(stats["g900-5"]["state"], "sampled")

    def test_launched_waits_until_all_three_sampled_and_never_resubmits(self):
        st = self._init(); st["current_round"] = "g900"
        rec = {"stage": "launched", "parent": "g899", "created_at": bl.iso(), "gpus": [0, 1, 2], "seeds": [1, 2, 3], "names": ["g900-3", "g900-4", "g900-5"], "launch_charged": True}
        st["rounds"]["g900"] = rec; st["in_flight_round"] = "g900"; st["launched_count"] = 1; bl.save(st)
        old = bl.rem; bl.rem = lambda cmd: (0, "g900-3 14 sampled\ng900-4 3 queued\ng900-5 14 sampled\n", "")
        calls = []
        oldrun = bl.run; bl.run = lambda *a, **k: calls.append(a) or types.SimpleNamespace(returncode=1, stdout="", stderr="must not fetch")
        try:
            out = bl.tick(st)
        finally:
            bl.rem = old; bl.run = oldrun
        self.assertEqual(out["status"], "waiting"); self.assertEqual(calls, [])
        self.assertEqual(rec["stage"], "launched"); self.assertEqual(st["launched_count"], 1)


if __name__ == "__main__":
    unittest.main()
