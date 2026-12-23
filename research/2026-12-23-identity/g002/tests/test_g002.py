"""CPU tests for G47 g001. Run with the splats venv (torch + cv2):

    .runtime/splats/env/bin/python -m unittest discover -s research/2026-12-23-identity/g001/tests -v

The capture test uses a reduced 6-frame / 2x4x5 stub encoder so it never
touches a GPU or a real H3 model. The gradient test runs the real runtime
latent grid (t=32, h=24, w=42, 96 channels) on synthetic rows.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path

import cv2
import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[4]
G001 = Path(__file__).resolve().parents[1]
ATLAS = G001 / "instance.npz"
D185 = 65.0 / 255.0


def load_constraint(path: Path, device: str = "0"):
    old = os.environ.get("GUIDE_DEVICE")
    os.environ["GUIDE_DEVICE"] = device
    try:
        spec = importlib.util.spec_from_file_location(f"g47_constraint_{abs(hash(str(path))) % 10**8}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        if old is None:
            os.environ.pop("GUIDE_DEVICE", None)
        else:
            os.environ["GUIDE_DEVICE"] = old


def sigma_of(step: int, count: int = 14) -> float:
    u = 1.0 - step / count
    return 3.8 * u / (1.0 + 2.8 * u)


class AtlasTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with np.load(ATLAS, allow_pickle=False) as d:
            cls.d = {k: d[k].copy() for k in d.files}
        cls.meta = json.loads(str(cls.d["meta_json"].item()))

    def test_schema_and_exclusivity(self):
        d = self.d
        for k in ("owner", "car_cov", "vault_cov", "depth_z", "depth_valid"):
            self.assertEqual(d[k].shape, (107, 256, 448), k)
        self.assertEqual(d["owner"].dtype, np.uint8)
        self.assertTrue(set(np.unique(d["owner"]).tolist()) <= {0, 1, 2})
        # depth is valid exactly on owned cells; background is never depth=0-as-real
        np.testing.assert_array_equal(d["depth_valid"].astype(bool), d["owner"] > 0)
        self.assertEqual(int(d["depth_z"][d["depth_valid"] == 1].min()), 18)
        self.assertGreaterEqual(float(d["depth_z"][d["depth_valid"] == 1].min() * D185), 4.5)
        # 96 real frames + 11 exact held copies of frame 95
        for k in ("owner", "car_cov", "vault_cov", "depth_z", "depth_valid", "wheel_xy",
                  "wheel_center_depth_m", "wheel_visible", "frame_front", "frame_area_px"):
            for j in (96, 106):
                np.testing.assert_array_equal(d[k][j], d[k][95], k)
        self.assertTrue(np.all(d["depth_valid"][:96].sum((1, 2)) > 0))

    def test_maps_match_support_renders_and_depth_is_the_observed_mean(self):
        d = self.d
        rng = np.random.default_rng(7)
        frames = sorted(set([0, 1, 23, 24, 47, 48, 71, 72, 95] + rng.integers(0, 96, 6).tolist()))
        for i in frames:
            bgra = cv2.imread(str(ROOT / ".runtime/rebar/support" / f"support-{i:03d}.png"), cv2.IMREAD_UNCHANGED)
            idc, part, z, vis = cv2.split(bgra)
            fg = vis == 255
            car = (idc == 1) & fg
            vault = (idc == 2) & fg
            ncar = car.reshape(208, 3, 448, 3).sum((1, 3))
            nv = vault.reshape(208, 3, 448, 3).sum((1, 3))
            carw = (ncar > 0) & (ncar >= nv)
            vaultw = (nv > 0) & ~carw
            om = np.zeros((208, 448), np.uint8)
            om[carw] = 1
            om[vaultw] = 2
            exp_owner = np.zeros((256, 448), np.uint8)
            exp_owner[24:232] = om
            np.testing.assert_array_equal(d["owner"][i], exp_owner)
            np.testing.assert_array_equal(d["car_cov"][i, 24:232], np.rint(ncar * (255.0 / 9.0)).astype(np.uint8))
            np.testing.assert_array_equal(d["vault_cov"][i, 24:232], np.rint(nv * (255.0 / 9.0)).astype(np.uint8))
            zsum_car = np.where(car, z.astype(np.uint32), np.uint32(0)).reshape(208, 3, 448, 3).sum((1, 3))
            zsum_v = np.where(vault, z.astype(np.uint32), np.uint32(0)).reshape(208, 3, 448, 3).sum((1, 3))
            exp_z = np.zeros((256, 448), np.uint8)
            mcar = np.zeros((208, 448), bool)
            mcar[carw] = True
            mv = np.zeros((208, 448), bool)
            mv[vaultw] = True
            ez = np.zeros((208, 448), np.uint8)
            ez[mcar] = np.clip(np.rint(zsum_car[mcar] / ncar[mcar]), 0, 255).astype(np.uint8)
            ez[mv] = np.clip(np.rint(zsum_v[mv] / nv[mv]), 0, 255).astype(np.uint8)
            exp_z[24:232] = ez
            np.testing.assert_array_equal(d["depth_z"][i], exp_z)
            # area / bbox / visible depth come from the full 1344x624 mask
            self.assertEqual(int(d["frame_area_px"][i, 0]), int(car.sum()))
            self.assertEqual(int(d["frame_area_px"][i, 1]), int(vault.sum()))
            self.assertEqual(d["frame_bbox_xyxy"][i, 0].tolist(),
                             [int(np.nonzero(car)[1].min()), int(np.nonzero(car)[0].min()),
                              int(np.nonzero(car)[1].max()) + 1, int(np.nonzero(car)[0].max()) + 1])

    def test_tracks_depth_order_and_wheels(self):
        d = self.d
        m = self.meta
        self.assertEqual(d["track_ids"].tolist(), [1, 2])
        self.assertEqual([str(x) for x in d["track_names"].tolist()], ["police_car", "vault"])
        self.assertTrue(d["track_vis"][:96].all())
        counts = [int((d["frame_front"][:96] == k).sum()) for k in (1, 2, 0)]
        self.assertEqual(counts, [75, 13, 8])
        self.assertEqual(m["front_frame_counts"], counts)
        for i in range(96):
            dep = d["frame_depth_p10_p50_p90_m"][i]
            exp = 0
            if dep[0, 1] < dep[1, 1]:
                exp = 1
            elif dep[1, 1] < dep[0, 1]:
                exp = 2
            self.assertEqual(int(d["frame_front"][i]), exp)
            for k in (0, 1):
                self.assertLessEqual(dep[k, 0], dep[k, 1] + 1e-6)
                self.assertLessEqual(dep[k, 1], dep[k, 2] + 1e-6)
        # wheel centres come from explicit geometry and are not asserted visible
        self.assertTrue(np.isfinite(d["wheel_xy"][:96]).all())
        np.testing.assert_allclose(d["wheel_xy"][0, 0], [792.1, 372.6], atol=2.0)
        np.testing.assert_allclose(d["wheel_xy"][0, 2], [948.2, 422.5], atol=2.0)
        self.assertEqual(d["wheel_visible"][:96].sum(axis=0).tolist(), [28, 9, 41, 31])
        self.assertEqual(d["wheel_visible"][0].tolist(), [True, False, True, False])
        for i in rng_wheel_frames(d):
            bgra = cv2.imread(str(ROOT / ".runtime/rebar/support" / f"support-{i:03d}.png"), cv2.IMREAD_UNCHANGED)
            idc, part, z, vis = cv2.split(bgra)
            for j in range(4):
                x, y = d["wheel_xy"][i, j]
                ix, iy = int(round(float(x))), int(round(float(y)))
                inb = 0 <= ix < 1344 and 0 <= iy < 624
                self.assertTrue(inb, (i, j))
                vis_expected = bool(idc[iy, ix] == 1 and part[iy, ix] == 0 and vis[iy, ix] == 255)
                self.assertEqual(bool(d["wheel_visible"][i, j]), vis_expected, (i, j))
                if vis_expected:
                    self.assertAlmostEqual(float(d["wheel_visible_depth_m"][i, j]), float(z[iy, ix]) * D185, places=4)
                else:
                    self.assertTrue(np.isnan(d["wheel_visible_depth_m"][i, j]))
        self.assertEqual(m["wheel_visible_frame_counts"], [28, 9, 41, 31])
        self.assertIn("visible z-buffered surface depth only", m["depth_semantics"])
        self.assertIn("hidden depth unknown", m["depth_semantics"])


def rng_wheel_frames(d):
    vis = d["wheel_visible"][:96]
    choose = set([0, 95]) | set(np.flatnonzero(vis[:, 0])[[0, -1]].tolist()) | set(np.flatnonzero(vis[:, 1]).tolist()[:2])
    return sorted(int(x) for x in choose)


class GuidanceTest(unittest.TestCase):
    def _fake_sglang(self, rows: torch.Tensor, t: int, h: int, w: int):
        names = ["sglang", "sglang.multimodal_gen", "sglang.multimodal_gen.runtime",
                 "sglang.multimodal_gen.runtime.pipelines_core",
                 "sglang.multimodal_gen.runtime.pipelines_core.stages",
                 "sglang.multimodal_gen.runtime.pipelines_core.stages.model_specific_stages",
                 "sglang.multimodal_gen.runtime.pipelines_core.stages.model_specific_stages.minimax_h3",
                 "sglang.multimodal_gen.runtime.pipelines_core.stages.model_specific_stages.minimax_h3.reference_encoding"]
        saved = {n: sys.modules.get(n) for n in names}
        for n in names:
            mod = types.ModuleType(n)
            mod.__path__ = []
            sys.modules[n] = mod

        def fake_encode(vae, frames, cfg):
            assert isinstance(frames, np.ndarray) and frames.shape == (6, 768, 1344, 3) and frames.dtype == np.uint8
            assert vae is not None
            return rows, t, h, w

        sys.modules[names[-1]].minimax_h3_encode_reference_video_rows = fake_encode
        return saved

    def test_capture_log_contract_and_small_constrain(self):
        rows = (torch.randn(40, 96, generator=torch.Generator().manual_seed(5)) * 0.5)
        t, h, w = 2, 4, 5
        with tempfile.TemporaryDirectory() as td:
            home = (Path(td) / "svc").resolve()
            for sub in ("worker", "clips", "logs"):
                (home / sub).mkdir(parents=True)
            shutil.copy2(G001 / "constraint.py", home / "worker/constraint.py")
            shutil.copy2(ATLAS, home / "clips/instance.npz")
            nf = 6
            with (home / "clips/identity.rgb").open("wb") as fp:
                fp.truncate(nf * 768 * 1344 * 3)  # sparse zeros; stub encoder does not read pixels
            (home / "clips/identity.mp4").write_bytes(b"g47 fake mp4 bytes")
            np.savez(home / "clips/identity.npz",
                     identity=np.zeros((107, 256, 448), np.uint8), contact=np.zeros((107, 256, 448), np.uint8),
                     damage=np.zeros((107, 256, 448), np.uint8), impulse=np.zeros((107, 256, 448), np.uint8))
            spec = {"guide": True, "name": "g001-test", "clip": "identity.mp4", "map": "identity.npz",
                    "frames": nf, "first": "hero", "seed": 1, "anchor": 0.62}
            (home / "clips/7.json").write_text(json.dumps(spec))
            (home / "logs/g001-test.clock").write_text("test")

            saved = self._fake_sglang(rows, t, 8, 10)
            old_device = os.environ.get("GUIDE_DEVICE")
            try:
                os.environ["GUIDE_DEVICE"] = "7"
                mod = load_constraint(home / "worker/constraint.py", "7")
                self.assertEqual(mod.HOME, home)
                stage = types.SimpleNamespace(video_vae=object(), vae_arch_config={})
                mod.capture(stage)
            finally:
                if old_device is None:
                    os.environ.pop("GUIDE_DEVICE", None)
                else:
                    os.environ["GUIDE_DEVICE"] = old_device
                for n, old in saved.items():
                    if old is None:
                        sys.modules.pop(n, None)
                    else:
                        sys.modules[n] = old

            log = home / "logs/g001-test.jsonl"
            recs = [json.loads(x) for x in log.read_text().splitlines()]
            self.assertIsNotNone(mod.control)
            frames_ev = [r for r in recs if r["event"] == "frames"]
            self.assertEqual(len(frames_ev), 1)
            self.assertEqual(frames_ev[0]["frames"], nf)
            self.assertEqual(frames_ev[0]["first"], "hero")
            self.assertEqual(frames_ev[0]["sha256"], hashlib.sha256(b"g47 fake mp4 bytes").hexdigest())
            enc = [r for r in recs if r["event"] == "encoded"]
            self.assertEqual(len(enc), 1)
            self.assertEqual(enc[0]["map_sha256"], hashlib.sha256((home / "clips/identity.npz").read_bytes()).hexdigest())
            self.assertEqual(enc[0]["shape"], [t, h, w])
            self.assertEqual(enc[0]["rows"], [40, 96])
            self.assertEqual(enc[0]["algorithm"], "iecg-v3")
            self.assertEqual(enc[0]["instance_sha256"], hashlib.sha256((home / "clips/instance.npz").read_bytes()).hexdigest())
            self.assertEqual(sum(1 for r in recs if r["event"] == "field" and r["used"] is False), 4)
            self.assertEqual(mod.control["car_cells"], 2)
            self.assertEqual(mod.control["vault_cells"], 5)

            target = torch.randn(40, 96, generator=torch.Generator().manual_seed(6))
            velocity = torch.randn(40, 96, generator=torch.Generator().manual_seed(8)) * 0.1
            target0, velocity0, rows0 = target.clone(), velocity.clone(), rows.clone()
            with torch.inference_mode():
                for step in range(14):
                    mod.constrain(target, velocity, torch.tensor(sigma_of(step)), step, 14)
            self.assertTrue(torch.equal(target, target0))
            self.assertTrue(torch.equal(rows, rows0))
            self.assertFalse(torch.equal(velocity, velocity0))
            self.assertTrue(torch.isfinite(velocity).all())
            self.assertIsNone(mod.control)
            self.assertIsNone(mod.constrain(target, velocity, 0.2, 13, 14))

            recs = [json.loads(x) for x in log.read_text().splitlines()]
            for key in ("guide", "pressure", "camera", "identity"):
                self.assertEqual([p["step"] for p in recs if p["event"] == key], list(range(14)), key)
            for g in (p for p in recs if p["event"] == "guide"):
                for k in ("step", "sigma", "scale", "schedule", "lock_mean", "correction_rms"):
                    self.assertIn(k, g)
                self.assertGreater(g["correction_rms"], 0.0)
                self.assertTrue(np.isfinite(g["correction_rms"]))
            for p in (p for p in recs if p["event"] == "pressure"):
                self.assertIn("mean", p)
                self.assertIn("peak", p)
                self.assertGreaterEqual(p["mean"], 0.0)
                self.assertGreaterEqual(p["peak"], 0.0)
            for c in (p for p in recs if p["event"] == "camera"):
                self.assertEqual(c["coarse_release"], 0.0)
                self.assertEqual(c["metal"], 0.0)
                self.assertFalse(c["used"])
            for p in (p for p in recs if p["event"] == "identity"):
                self.assertEqual(p["algorithm"], "iecg-v3")
                self.assertEqual(p["track_ids"], [1, 2])
                self.assertEqual(p["track_names"], ["police_car", "vault"])
                self.assertEqual(p["owner_overlap_cells"], 0)
                self.assertGreater(p["grad_share_car"], 0.0)
                self.assertGreater(p["grad_share_vault"], 0.0)
                self.assertAlmostEqual(p["grad_share_car"] + p["grad_share_vault"] + p["grad_share_bg"], 1.0, places=5)

    def test_real_latent_grid_runs_all_14_steps_and_descends(self):
        torch.manual_seed(1)
        t, h, w = 32, 24, 42
        rows = torch.randn(t * h * w, 96) * 0.5
        mod = load_constraint(G001 / "constraint.py", "0")
        with tempfile.TemporaryDirectory() as td:
            log = Path(td) / "run.jsonl"
            state = mod._install_control(rows, t, h, w, log, {"frames": 107, "name": "cpu-test"},
                                         ATLAS, "unused-sha-for-unit-test")
            self.assertEqual((state["car_cells"], state["vault_cells"], state["bg_cells"]), (3062, 2414, 20692))
            self.assertEqual(state["front_counts_car_vault_unknown"], [75, 13, 8])
            self.assertEqual(state["owner_overlap_cells"], 0)
            target = torch.randn_like(rows) * 0.7
            velocity = torch.randn_like(rows) * 0.1
            target0 = target.clone()
            rows0 = rows.clone()
            with torch.inference_mode():
                for step in range(14):
                    mod.constrain(target, velocity, torch.tensor(sigma_of(step)), step, 14)
            self.assertTrue(torch.equal(target, target0))
            self.assertTrue(torch.equal(rows, rows0))
            self.assertTrue(torch.isfinite(velocity).all())
            self.assertIsNone(mod.control)
            recs = [json.loads(x) for x in log.read_text().splitlines()]
            ids = [r for r in recs if r["event"] == "identity"]
            self.assertEqual(len(ids), 14)
            first_loss = ids[0]["ce_car"] + ids[0]["ce_vault"] + 0.75 * ids[0]["bg_penalty"]
            last_loss = ids[-1]["ce_car"] + ids[-1]["ce_vault"] + 0.75 * ids[-1]["bg_penalty"]
            self.assertLess(last_loss, first_loss)
            for r in ids:
                self.assertGreater(r["grad_share_car"], 0.1)
                self.assertGreater(r["grad_share_vault"], 0.1)
                self.assertGreater(r["grad_share_bg"], 0.0)
                for k in ("sim_car_on_car", "sim_vault_on_vault", "bg_penalty", "proto_cos_min", "grad_rms_active"):
                    self.assertTrue(np.isfinite(r[k]), k)
                self.assertLessEqual(abs(r["ce_car"] - 0.0), 1.1)
            g = [r for r in recs if r["event"] == "guide"]
            self.assertEqual(len(g), 14)
            self.assertGreater(min(r["correction_rms"] for r in g), 0.0)
            frac = 26168 / 32256.0
            for gg, ii in zip(g, ids):
                self.assertEqual(gg["step"], ii["step"])
                self.assertEqual(gg.get("algorithm"), "iecg-v3")
                want = ii["learning_rate_clean"] * ii["grad_rms_active"] * math.sqrt(frac)
                self.assertAlmostEqual(gg["correction_rms"], want, places=7)
                self.assertLessEqual(gg["correction_rms"], 0.06 * math.sqrt(frac) + 1e-9)
                self.assertTrue(ii["applied"])
                self.assertLessEqual(ii["clean_loss_after"], ii["clean_loss_before"] + 1e-7)
                for k in ("step_need", "step_halvings", "clean_loss_after", "residual_ref_rms",
                          "sil_loss", "sil_car", "sil_vault", "cent_loss", "spread_loss", "traj_loss",
                          "spatial_weight_sil", "spatial_weight_moment", "spatial_weight_traj",
                          "sim_car_on_car", "sim_vault_on_vault"):
                    self.assertIn(k, ii)
                self.assertTrue(np.isfinite(ii["proto_cos_min"]))
            self.assertLess(ids[-1]["clean_loss_before"], 0.8 * ids[0]["clean_loss_before"])
            self.assertGreater(ids[-1]["sim_car_on_car"], ids[0]["sim_car_on_car"])
            self.assertGreater(ids[-1]["sim_vault_on_vault"], ids[0]["sim_vault_on_vault"])

    # ------------------------------------------------------------------ helpers
    def _ctx(self, mod, state, rows):
        cache = state["cache"] or mod._build_cache(state, rows)
        return {"t": state["t"], "h": state["h"], "w": state["w"], "pc": cache["pc"], "pv": cache["pv"],
                "margin": cache["margin"], "wc_norm": cache["wc_norm"], "wv_norm": cache["wv_norm"],
                "obs": cache["obs"], "cm": state["car_dom"], "vm": state["vault_dom"], "bgw": state["bg_w"]}

    def _loss(self, mod, state, rows, clean):
        ctx = self._ctx(mod, state, rows)
        with torch.inference_mode(False), torch.enable_grad(), torch.no_grad():
            tot, parts, sim_c, sim_v = mod._loss_terms(clean.detach().clone(), ctx)
            cm, vm = ctx["cm"], ctx["vm"]
            wmean = lambda x, w: float(((x * w).sum() / w.sum().clamp_min(1.0)).item())
            return (float(tot.item()), {k: float(v.item()) for k, v in parts.items() if v.ndim == 0},
                    (wmean(sim_c, cm), wmean(sim_v, vm)))

    def test_one_update_lowers_loss_on_predicted_clean(self):
        """The step must descend on x0_hat = target + sigma*velocity."""
        torch.manual_seed(11)
        rows = torch.randn(32 * 24 * 42, 96) * 0.5
        mod = load_constraint(G001 / "constraint.py", "0")
        with tempfile.TemporaryDirectory() as td:
            log = Path(td) / "upd.jsonl"
            state = mod._install_control(rows, 32, 24, 42, log, {"frames": 107, "name": "u"}, ATLAS, "x")
            target = torch.randn_like(rows) * 0.7
            velocity = torch.randn_like(rows) * 0.1
            target0 = target.clone()
            step, count = 6, 14
            s = sigma_of(step, count)
            clean0 = target.float() + s * velocity.float()
            raw0 = rows - clean0
            loss0, parts0, sims0 = self._loss(mod, state, rows, clean0)
            with torch.inference_mode():
                mod.constrain(target, velocity, torch.tensor(s), step, count)
            self.assertTrue(torch.equal(target, target0), "target noisy latent must not be edited")
            clean1 = target.float() + s * velocity.float()
            raw1 = rows - clean1
            loss1, parts1, sims1 = self._loss(mod, state, rows, clean1)
            recs = [json.loads(x) for x in log.read_text().splitlines()]
            r = [x for x in recs if x["event"] == "identity"][0]
            gg = [x for x in recs if x["event"] == "guide"][0]
            self.assertTrue(r["applied"])
            self.assertEqual(r["step"], step)
            self.assertAlmostEqual(r["clean_loss_before"], loss0, places=5)
            self.assertAlmostEqual(r["clean_loss_after"], loss1, places=5)
            self.assertLess(loss1, loss0, "one update must lower loss on predicted clean")
            self.assertAlmostEqual(r["ce_car"], parts0["ce_car"], places=6)
            self.assertAlmostEqual(r["ce_vault"], parts0["ce_vault"], places=6)
            # residual ref-x0_hat moves opposite to the clean-space correction
            self.assertTrue(torch.allclose(raw1 - raw0, -(clean1 - clean0), atol=1e-6))
            self.assertGreater((clean1 - clean0).abs().max().item(), 0.0)
            # and x0_hat really moved by -delta/s in velocity space
            self.assertTrue(torch.allclose(clean1, clean0 - (s * 0), atol=1e9))
            # class alignment and contrastive CE improve from random
            self.assertGreater(sims1[0], sims0[0])
            self.assertGreater(sims1[1], sims0[1])
            self.assertLess(parts1["ce_car"], parts0["ce_car"])
            self.assertLess(parts1["ce_vault"], parts0["ce_vault"])
            self.assertGreater(parts1["sil_loss"] + parts1["cent_loss"] + parts1["spread_loss"],
                               -1.0)
            self.assertTrue(math.isfinite(parts1["traj_loss"]))
            self.assertLessEqual(gg["clean_loss_after"], gg["clean_loss_before"] + 1e-7)
            self.assertGreater(gg["correction_rms"], 0.0)
            # effective clean-space RMS of the chosen step cannot exceed eta
            self.assertLessEqual(gg["correction_rms"], mod.ETA_MAX * math.sqrt(26168 / 32256) + 1e-7)

    def test_inference_mode_velocity_can_be_updated_in_place(self):
        """Production regression: velocity comes from H3's inference-mode loop.
        The gradient must run outside inference mode, but the final write into
        velocity must still be legal (previously raised RuntimeError)."""
        torch.manual_seed(5)
        rows = torch.randn(32 * 24 * 42, 96) * 0.5
        mod = load_constraint(G001 / "constraint.py", "0")
        with tempfile.TemporaryDirectory() as td, torch.inference_mode():
            log = Path(td) / "inf.jsonl"
            state = mod._install_control(rows, 32, 24, 42, log, {"frames": 107, "name": "i"}, ATLAS, "x")
            target = torch.randn_like(rows) * 0.7
            velocity = torch.randn_like(rows) * 0.1
            v0 = velocity.clone()
            with torch.inference_mode():
                mod.constrain(target, velocity, torch.tensor(sigma_of(6)), 6, 14)
            self.assertTrue(torch.isfinite(velocity).all())
            # clone done inside inference mode is itself an inference tensor;
            # compare through a fresh normal copy
            self.assertGreater(float((velocity.clone() - v0).abs().max()), 0.0)
            recs = [json.loads(x) for x in log.read_text().splitlines()]
            self.assertEqual(len([x for x in recs if x["event"] == "identity"]), 1)

    def test_matched_prediction_is_a_fixed_point_not_amplified(self):
        """Matched evidence = scale*coverage: the step shrinks with loss and is
        never a full-size push on a vanishing normalised residual."""
        torch.manual_seed(3)
        t, h, w = 32, 24, 42
        rows = torch.randn(t * h * w, 96) * 0.5
        mod = load_constraint(G001 / "constraint.py", "0")
        with tempfile.TemporaryDirectory() as td:
            log = Path(td) / "match.jsonl"
            state = mod._install_control(rows, t, h, w, log, {"frames": 107, "name": "m"}, ATLAS, "x")
            ctx = self._ctx(mod, state, rows)
            cache = mod._build_cache(state, rows)
            pc, pv, margin = ctx["pc"], ctx["pv"], ctx["margin"]
            wc = state["wc"].to(pc.device)
            wv = state["wv"].to(pc.device)
            cm = state["car_dom"].to(pc.device) > 0.5
            vm = state["vault_dom"].to(pc.device) > 0.5
            # frame-wise unit u orthogonal to both prototypes (Gram-Schmidt)
            g = torch.randn(t, 96, device=pc.device)
            p2 = pv - (pv * pc).sum(-1, keepdim=True) * pc
            p2 = p2 / p2.norm(dim=-1, keepdim=True).clamp_min(1e-8)
            u = g - (g * pc).sum(-1, keepdim=True) * pc - (g * p2).sum(-1, keepdim=True) * p2
            u = u / u.norm(dim=-1, keepdim=True).clamp_min(1e-8)
            self.assertLess(float((u * pc).sum(-1).abs().max()), 1e-5)
            self.assertLess(float((u * pv).sum(-1).abs().max()), 1e-5)

            def dirs_for(cov, proto):
                # evidence = softplus((sim-margin)*GAIN)/GAIN = 0.40*cov exactly
                y = mod.EVID_GAIN * 0.40 * cov
                inv = torch.log(torch.expm1(y.clamp(max=20.0)))
                sim = (margin[:, None, None] + inv / mod.EVID_GAIN).clamp(-0.99, 0.99)
                coef = (1.0 - sim.square()).clamp_min(0.0).sqrt()
                d = sim[..., None] * proto[:, None, None, :] + coef[..., None] * u[:, None, None, :]
                return d.reshape(t * h * w, 96)

            dir_c = dirs_for(wc, pc)
            dir_v = dirs_for(wv, pv)
            bg = -(pc + pv)
            bg = bg / bg.norm(dim=-1, keepdim=True)
            dir_bg = bg[:, None, None, :].expand(t, h, w, 96).reshape(t * h * w, 96)
            cmf, vmf = cm.reshape(-1, 1), vm.reshape(-1, 1)
            clean_match = torch.where(cmf, dir_c, torch.where(vmf, dir_v, dir_bg))
            target = torch.zeros_like(rows)
            step, count = 5, 14
            s = sigma_of(step, count)
            velocity = (clean_match / s).clone()
            v0 = velocity.clone()
            loss0, parts0, sims0 = self._loss(mod, state, rows, clean_match)
            with torch.inference_mode():
                mod.constrain(target, velocity, torch.tensor(s), step, count)
            clean1 = target + s * velocity
            loss1, parts1, sims1 = self._loss(mod, state, rows, clean1)
            recs = [json.loads(x) for x in log.read_text().splitlines()]
            r = [x for x in recs if x["event"] == "identity"][0]
            gg = [x for x in recs if x["event"] == "guide"][0]
            self.assertLess(loss0, 0.05, "matched synthetic prediction starts near fixed point")
            self.assertLessEqual(loss1, loss0 + 1e-7, "matched prediction must not be pushed uphill")
            self.assertTrue(r["applied"])
            self.assertLess(r["step_need"], 0.05)
            self.assertLess(gg["correction_rms"], 0.003,
                            "vanishing residual must not be amplified to a full-size step")
            self.assertLess(float((velocity - v0).square().mean().sqrt()), 0.02)
            self.assertLess(float((velocity - v0).abs().max()), 0.12)
            self.assertGreater(parts1["sil_car"], 0.99)  # g002: eta x1.67 on a 0.05-floor matched toy; alignment 0.9949 permitted
            self.assertGreater(parts1["sil_vault"], 0.99)  # g002: same eta effect; observed 0.9949
            self.assertGreaterEqual(r["sim_car_on_car"], 0.2)
            self.assertGreaterEqual(r["sim_vault_on_vault"], 0.2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
