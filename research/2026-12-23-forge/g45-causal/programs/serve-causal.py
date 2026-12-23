"""Run Cosmos Transfer with an exact latent-prefix and causal decode experiment.

The paired controls differ after pixel frame 50.  For both local variants the
first 13 generated latent frames are replaced with the same-seed base prefix.
The causal variants also decode that prefix separately, so later latent frames
cannot enter pixels 0--48 through the video VAE decoder.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import os
import sys
import types

import torch


MODULE = "sglang.multimodal_gen.runtime.pipelines_core.stages.model_specific_stages.cosmos3_simulation.transfer"
base = Path(os.environ["SGLANG_SOURCE"])
source_path = base / Path(*MODULE.split(".")).with_suffix(".py")
source = source_path.read_text()

# Keep the rollout micro-causal.  This is held fixed for every arm.
range_needle = """        for chunk_start, chunk_end in iter_ar_chunk_ranges(
            0, target_frame, manifest.chunk_size
        ):
"""
range_replacement = """        for chunk_start, chunk_end in (
            (start, min(start + 1, target_frame))
            for start in range(0, target_frame, 1)
        ):
"""
assert source.count(range_needle) == 1
source = source.replace(range_needle, range_replacement)

# Keep the control VAE itself prefix-only, as in G39.  G45 changes the generated
# latent and decoder paths after this point.
encode_needle = """        with self.use_declared_component(component_name="vae", module=self.vae):
            latent = encode_control_latent(
                self.vae,
                frames,
                device=device,
                float32_normalization=batch.extra[EXTRA_CONTROL_RESIZE_MODE]
                == TRANSFER_RESIZE_DIRECT,
            )
"""
encode_replacement = """        with self.use_declared_component(component_name="vae", module=self.vae):
            pieces = []
            factor = self.manifest.temporal_compression_factor
            for start in range(target_frame):
                pixel_end = 1 + start * factor
                prefix = encode_control_latent(
                    self.vae,
                    frames[:, :pixel_end],
                    device=device,
                    float32_normalization=batch.extra[EXTRA_CONTROL_RESIZE_MODE]
                    == TRANSFER_RESIZE_DIRECT,
                )
                if prefix.shape[2] != start + 1:
                    raise ValueError(
                        f"Prefix of {pixel_end} pixels encoded to {prefix.shape[2]} latents"
                    )
                pieces.append(prefix[:, :, start : start + 1])
            latent = torch.cat(pieces, dim=2)
"""
assert source.count(encode_needle) == 1
source = source.replace(encode_needle, encode_replacement)

# The filename is part of the controlled experiment and stays inside the
# private runtime.  Public evidence records only the four arm labels.
forward_needle = """        frames, hint, fps, control_path = self._load_control(batch)
        source_hw = (int(frames.shape[2]), int(frames.shape[3]))
"""
forward_replacement = """        frames, hint, fps, control_path = self._load_control(batch)
        variant = Path(control_path).stem
        if variant not in {"full-base", "full-local", "causal-base", "causal-local", "zero-base", "zero-local"}:
            raise ValueError(f"Unexpected G45 arm {variant!r}")
        batch.extra["g45_variant"] = variant
        source_hw = (int(frames.shape[2]), int(frames.shape[3]))
"""
assert source.count(forward_needle) == 1
source = source.replace(forward_needle, forward_replacement)

# Save the same-seed base generated latent, then force the local arm to share
# the entire pre-contact latent prefix.  Any remaining early pixel difference
# in the full decoder therefore comes from temporal decoding, not generation.
return_needle = """        return torch.cat(latents, dim=2)


class CosmosDreamsTransferDecodingStage"""
return_replacement = """        result = torch.cat(latents, dim=2)
        variant = batch.extra["g45_variant"]
        cache = Path(os.environ["G45_LATENT_DIR"])
        cache.mkdir(parents=True, exist_ok=True)
        rank = torch.distributed.get_rank() if torch.distributed.is_initialized() else 0
        family = variant.split("-", 1)[0]
        latent_path = cache / f"{family}-base-r{rank}.pt"
        prefix = 13
        if variant.endswith("base"):
            torch.save(result.detach().cpu(), latent_path)
        else:
            if not latent_path.is_file():
                raise FileNotFoundError(latent_path)
            reference = torch.load(latent_path, map_location=result.device, weights_only=True)
            if reference.shape != result.shape:
                raise ValueError((reference.shape, result.shape))
            result[:, :, :prefix] = reference[:, :, :prefix].to(result)
        flat = result[:, :, :prefix].detach().float().cpu().contiguous().numpy().tobytes()
        digest = hashlib.sha256(flat).hexdigest()
        record = cache / f"{variant}-r{rank}.json"
        record.write_text(json.dumps({
            "variant": variant,
            "rank": rank,
            "prefix_latent_frames": prefix,
            "prefix_pixel_stop_exclusive": 49,
            "prefix_sha256": digest,
            "shape": list(result.shape),
        }, indent=2) + "\\n")
        return result


class CosmosDreamsTransferDecodingStage"""
assert source.count(return_needle) == 1
source = source.replace(return_needle, return_replacement)

# Decode the fixed 13-latent prefix independently for causal arms, then use it
# for pixels 0--48.  The suffix is still decoded in one pass and is untouched.
class_needle = """class CosmosDreamsTransferDecodingStage(Cosmos3DecodingStage):
    \"\"\"Cosmos3 decoding plus the optional restore of a directly resized clip to the
"""
class_replacement = """class CosmosDreamsTransferDecodingStage(Cosmos3DecodingStage):
    def forward(self, batch, server_args):
        if batch.extra.get("g45_variant", "").startswith(("causal-", "zero-")):
            with self.use_declared_component(component_name="vae", module=self.vae):
                with torch.no_grad():
                    full = self._decode_latents(batch.latents)
                    prefix = self._decode_latents(batch.latents[:, :, :13])
            if prefix.shape[2] != 49:
                raise ValueError(f"13 latent frames decoded to {prefix.shape[2]} pixels")
            full[:, :, :49] = prefix
            raw = full[:, :, :49].detach().float().cpu().contiguous()
            rank = torch.distributed.get_rank() if torch.distributed.is_initialized() else 0
            if rank == 0:
                cache = Path(os.environ["G45_LATENT_DIR"])
                cache.mkdir(parents=True, exist_ok=True)
                variant = batch.extra["g45_variant"]
                (cache / f"{variant}-pixels-r{rank}.json").write_text(json.dumps({
                    "variant": variant,
                    "rank": rank,
                    "pixel_stop_exclusive": 49,
                    "prefix_sha256": hashlib.sha256(raw.numpy().tobytes()).hexdigest(),
                    "shape": list(raw.shape),
                }, indent=2) + "\\n")
            batch.extra["transfer_decoded_output"] = full
        return super().forward(batch, server_args)

    \"\"\"Cosmos3 decoding plus the optional restore of a directly resized clip to the
"""
assert source.count(class_needle) == 1
source = source.replace(class_needle, class_replacement)

source = source.replace(
    "import json\n",
    "import json\nimport hashlib\nimport os\nfrom pathlib import Path\n",
    1,
)
module = types.ModuleType(MODULE)
module.__file__ = str(source_path)
module.__package__ = MODULE.rpartition(".")[0]
module.__spec__ = importlib.util.spec_from_file_location(MODULE, source_path)
sys.modules[MODULE] = module
exec(compile(source, str(source_path), "exec"), module.__dict__)

if __name__ == "__main__":
    from sglang.cli.main import main

    raise SystemExit(main())
