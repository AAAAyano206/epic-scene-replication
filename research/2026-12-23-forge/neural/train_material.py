#!/usr/bin/env python3
"""Learn a bounded material residual without copying H3 pixels into the render.

The network observes only the physical render.  Two H3 takes are used as a noisy
supervision pair.  Pixels on which they disagree receive little or no weight,
which prevents either take's invented geometry from becoming a target.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

import cv2 as cv
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F


def read_video(path: Path) -> np.ndarray:
    cap = cv.VideoCapture(str(path))
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame[:, :, ::-1].copy())
    cap.release()
    arr = np.asarray(frames, dtype=np.uint8)
    if arr.shape != (96, 624, 1344, 3):
        raise ValueError(f"unexpected video shape for {path}: {arr.shape}")
    return arr


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class MaterialField(nn.Module):
    """Small translation-equivariant material field with a bounded RGB residual."""

    def __init__(self, bound: float):
        super().__init__()
        self.bound = bound
        self.net = nn.Sequential(
            nn.Conv2d(6, 32, 3, padding=1), nn.SiLU(),
            nn.Conv2d(32, 32, 3, padding=1), nn.SiLU(),
            nn.Conv2d(32, 24, 3, padding=1), nn.SiLU(),
            nn.Conv2d(24, 3, 1),
        )
        nn.init.zeros_(self.net[-1].weight)
        nn.init.zeros_(self.net[-1].bias)

    def forward(self, rgb: torch.Tensor) -> torch.Tensor:
        # Local mean and gradient magnitude expose illumination and surface detail.
        mean = F.avg_pool2d(rgb, 7, stride=1, padding=3)
        lum = rgb.mean(1, keepdim=True)
        gx = F.pad(lum[:, :, :, 1:] - lum[:, :, :, :-1], (0, 1, 0, 0))
        gy = F.pad(lum[:, :, 1:] - lum[:, :, :-1], (0, 0, 0, 1))
        grad = torch.sqrt(gx.square() + gy.square() + 1e-6)
        features = torch.cat((rgb, mean.mean(1, keepdim=True), grad, lum), dim=1)
        residual = torch.tanh(self.net(features)) * self.bound
        return (rgb + residual).clamp(0, 1)


def gradients(x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    return x[:, :, :, 1:] - x[:, :, :, :-1], x[:, :, 1:] - x[:, :, :-1]


def agreement_targets(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    af = a.astype(np.float32) / 255
    bf = b.astype(np.float32) / 255
    target = (af + bf) * .5
    disagreement = np.mean(np.abs(af - bf), axis=-1, keepdims=True)
    # A hard gate removes pixels where the two H3 samples invent different shapes.
    weight = np.exp(-18 * disagreement) * (disagreement < .105)
    return target.astype(np.float32), weight.astype(np.float32)


def train(args: argparse.Namespace) -> None:
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    device = torch.device(f"cuda:{args.gpu}")
    source = read_video(args.source)
    take_a = read_video(args.take_a)
    take_b = read_video(args.take_b)
    target, confidence = agreement_targets(take_a, take_b)
    holdout = np.arange(7, 96, 8)
    train_ids = np.setdiff1d(np.arange(96), holdout)
    model = MaterialField(args.bound).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=2e-4)
    rng = np.random.default_rng(args.seed)
    started = time.time()
    model.train()
    for step in range(args.steps):
        ids = rng.choice(train_ids, args.batch)
        xs, ys, ws = [], [], []
        for idx in ids:
            y = int(rng.integers(0, source.shape[1] - args.patch))
            x = int(rng.integers(0, source.shape[2] - args.patch))
            ss = np.s_[idx, y:y + args.patch, x:x + args.patch]
            xs.append(source[ss]); ys.append(target[ss]); ws.append(confidence[ss])
        x = torch.from_numpy(np.asarray(xs)).permute(0, 3, 1, 2).float().to(device) / 255
        y = torch.from_numpy(np.asarray(ys)).permute(0, 3, 1, 2).to(device)
        w = torch.from_numpy(np.asarray(ws)).permute(0, 3, 1, 2).to(device)
        pred = model(x)
        data = ((pred - y).abs() * w).sum() / (w.sum() * 3 + 1e-6)
        px, py = gradients(pred); xx, xy = gradients(x)
        structure = (px - xx).abs().mean() + (py - xy).abs().mean()
        residual = (pred - x).square().mean()
        loss = data + args.edge * structure + .12 * residual
        opt.zero_grad(set_to_none=True); loss.backward(); opt.step()
        if step % 100 == 0:
            print(step, float(loss), float(data), float(structure), flush=True)
    model.eval()
    metrics = []
    with torch.no_grad():
        for idx in holdout:
            x = torch.from_numpy(source[idx]).permute(2, 0, 1)[None].float().to(device) / 255
            y = torch.from_numpy(target[idx]).permute(2, 0, 1)[None].to(device)
            w = torch.from_numpy(confidence[idx]).permute(2, 0, 1)[None].to(device)
            pred = model(x)
            before = ((x-y).abs()*w).sum()/(w.sum()*3+1e-6)
            after = ((pred-y).abs()*w).sum()/(w.sum()*3+1e-6)
            px,py=gradients(pred);xx,xy=gradients(x)
            edge_delta=((px-xx).abs().mean()+(py-xy).abs().mean()).item()
            metrics.append((float(before), float(after), edge_delta, float(w.mean())))
    avg = np.mean(metrics, axis=0)
    args.output.mkdir(parents=True, exist_ok=True)
    torch.save({"state": model.cpu().state_dict(), "bound": args.bound}, args.output / "model.pt")
    report = {
        "variant": args.variant, "gpu": args.gpu, "seed": args.seed,
        "steps": args.steps, "bound": args.bound, "edge_weight": args.edge,
        "holdout_frames": holdout.tolist(), "holdout_l1_before": float(avg[0]),
        "holdout_l1_after": float(avg[1]), "edge_delta": float(avg[2]),
        "mean_target_confidence": float(avg[3]), "elapsed_s": time.time()-started,
        "inputs": {str(p.name): sha(p) for p in (args.source,args.take_a,args.take_b)},
        "method": "bounded convolutional residual; H3 pixels only supervise agreement regions",
    }
    (args.output / "metrics.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--take-a", type=Path, required=True)
    p.add_argument("--take-b", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--variant", required=True)
    p.add_argument("--gpu", type=int, required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--bound", type=float, required=True)
    p.add_argument("--edge", type=float, default=2.6)
    p.add_argument("--steps", type=int, default=900)
    p.add_argument("--batch", type=int, default=5)
    p.add_argument("--patch", type=int, default=160)
    train(p.parse_args())
