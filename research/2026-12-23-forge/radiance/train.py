#!/usr/bin/env python3
"""Fit per-Gaussian view-dependent RGB and opacity with PyTorch."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch


def evaluate(base, linear, opacity, gid, view, target, background):
    colour = torch.sigmoid(base[gid] + torch.einsum("bij,bj->bi", linear[gid], view))
    alpha = torch.sigmoid(opacity[gid])
    composite = alpha * colour + (1 - alpha) * background
    mse = torch.mean((composite - target) ** 2)
    return mse, colour, alpha


def run(dataset: Path, output: Path, steps: int) -> None:
    torch.manual_seed(4204)
    np.random.seed(4204)
    data = np.load(dataset)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    tensors = {
        key: torch.as_tensor(data[key], device=device)
        for key in ("gaussian", "view", "target", "background", "train")
    }
    tensors["gaussian"] = tensors["gaussian"].long()
    for key in ("view", "target", "background"):
        tensors[key] = tensors[key].float()
    train_id = torch.nonzero(tensors["train"], as_tuple=False).flatten()
    held_id = torch.nonzero(~tensors["train"], as_tuple=False).flatten()
    count = len(data["vertex_index"])
    base = torch.nn.Parameter(torch.zeros(count, 3, device=device))
    linear = torch.nn.Parameter(torch.zeros(count, 3, 3, device=device))
    opacity = torch.nn.Parameter(torch.full((count, 1), .6, device=device))
    optimizer = torch.optim.Adam([base, linear, opacity], lr=.035)
    history = []
    batch = min(65536, len(train_id))
    for step in range(steps):
        pick = train_id[torch.randint(len(train_id), (batch,), device=device)]
        mse, _colour, alpha = evaluate(base, linear, opacity,
                                       tensors["gaussian"][pick], tensors["view"][pick],
                                       tensors["target"][pick], tensors["background"][pick])
        loss = mse + 2e-4 * alpha.mean() + 2e-5 * linear.square().mean()
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()
        if step % 50 == 0 or step == steps - 1:
            with torch.no_grad():
                held, _, held_alpha = evaluate(base, linear, opacity,
                                                tensors["gaussian"][held_id], tensors["view"][held_id],
                                                tensors["target"][held_id], tensors["background"][held_id])
            history.append({"step": step, "train_mse": float(mse.detach()),
                            "holdout_mse": float(held), "mean_opacity": float(held_alpha.mean())})
    output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        output,
        base=base.detach().cpu().numpy(), linear=linear.detach().cpu().numpy(),
        opacity=torch.sigmoid(opacity).detach().cpu().numpy(),
        vertex_index=data["vertex_index"], kind=data["gaussian_kind"],
    )
    report = {
        "device": str(device), "gpu": torch.cuda.get_device_name() if device.type == "cuda" else None,
        "steps": steps, "observations": int(len(data["tick"])),
        "train_observations": int(data["train"].sum()),
        "holdout_observations": int((~data["train"]).sum()), "history": history,
        "final_train_psnr_db": float(-10 * np.log10(max(history[-1]["train_mse"], 1e-12))),
        "final_holdout_psnr_db": float(-10 * np.log10(max(history[-1]["holdout_mse"], 1e-12))),
    }
    output.with_suffix(".json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--steps", type=int, default=600)
    args = parser.parse_args()
    run(args.dataset, args.output, args.steps)
