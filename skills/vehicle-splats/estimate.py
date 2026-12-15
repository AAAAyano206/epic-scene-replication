"""Infer relative disparity for splat initialization."""

import os, sys, time, json
from pathlib import Path
from PIL import Image
import numpy as np

BASE = Path(__file__).resolve().parents[2]
D = BASE / ".runtime/splats"
B = BASE / "research/2026-12-14-vehicle-splats"
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
import torch
from transformers import AutoImageProcessor, AutoModelForDepthEstimation


def main(names):
    t0 = time.perf_counter()
    torch.manual_seed(411)
    torch.set_num_threads(4)
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    pre = AutoImageProcessor.from_pretrained(D / "dav2", use_fast=False)
    model = AutoModelForDepthEstimation.from_pretrained(D / "dav2").to(device).eval()
    for name in names:
        rgb = Image.open(B / f"outputs/inputs/{name}.png").convert("RGB")
        h, w = rgb.height, rgb.width
        dat = []
        for side in (518, 700):
            inp = pre(
                images=rgb, return_tensors="pt", size={"height": side, "width": side}
            ).pixel_values
            print("input", name, inp.shape, device, flush=True)
            with torch.inference_mode():
                pred = model(pixel_values=inp.to(device)).predicted_depth.cpu()
                pred = torch.nn.functional.interpolate(
                    pred[:, None], size=(h, w), mode="bicubic", align_corners=False
                )[0, 0].numpy()
            dat.append(pred)
        x, y = dat
        a, b = np.polyfit(y.ravel()[::28], x.ravel()[::28], 1)
        z = (0.43 * x + 0.57 * (y * a + b)).astype("f")
        assert np.isfinite(z).all()
        np.save(B / f"outputs/{name}-disparity.npy", z)
        stats = dict(
            size=[w, h],
            elapsed=time.perf_counter() - t0,
            device=device,
            torch=torch.__version__,
            percentiles=np.percentile(z, [0, 1, 10, 50, 90, 99, 100]).tolist(),
            fit=[float(a), float(b)],
        )
        (B / f"logs/{name}-depth.json").write_text(json.dumps(stats, indent=2) + "\n")
        print(stats, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
