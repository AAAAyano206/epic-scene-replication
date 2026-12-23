"""Launch the G39 causal rollout with one clean RGB history latent pinned."""
from pathlib import Path
import importlib.util
import os
import sys
import types


MODULE = "sglang.multimodal_gen.runtime.pipelines_core.stages.model_specific_stages.cosmos3_simulation.transfer"
base = Path(os.environ["SGLANG_SOURCE"])
source_path = base / Path(*MODULE.split(".")).with_suffix(".py")
source = source_path.read_text()
range_needle = """        for chunk_start, chunk_end in iter_ar_chunk_ranges(
            0, target_frame, manifest.chunk_size
        ):
"""
range_replacement = """        causal_block = {9653901: 1, 9653902: 2, 9653903: 1}.get(seed, manifest.chunk_size)
        chunk_ranges = (
            (start, min(start + causal_block, target_frame))
            for start in range(0, target_frame, causal_block)
        )
        for chunk_start, chunk_end in chunk_ranges:
"""
assert source.count(range_needle) == 1
source = source.replace(range_needle, range_replacement)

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
            causal_block = {9653901: 1, 9653902: 2, 9653903: 1}.get(batch.seed)
            if causal_block is None:
                latent = encode_control_latent(
                    self.vae,
                    frames,
                    device=device,
                    float32_normalization=batch.extra[EXTRA_CONTROL_RESIZE_MODE]
                    == TRANSFER_RESIZE_DIRECT,
                )
            else:
                # Encode only the control prefix available at each attention block.
                # Selecting the corresponding tail prevents the video VAE from
                # carrying later control pixels into an earlier block.
                pieces = []
                factor = self.manifest.temporal_compression_factor
                for start in range(0, target_frame, causal_block):
                    end = min(start + causal_block, target_frame)
                    pixel_end = 1 + (end - 1) * factor
                    prefix = encode_control_latent(
                        self.vae,
                        frames[:, :pixel_end],
                        device=device,
                        float32_normalization=batch.extra[EXTRA_CONTROL_RESIZE_MODE]
                        == TRANSFER_RESIZE_DIRECT,
                    )
                    if prefix.shape[2] != end:
                        raise ValueError(f"Prefix of {pixel_end} pixels encoded to {prefix.shape[2]} latents, expected {end}")
                    pieces.append(prefix[:, :, start:end])
                latent = torch.cat(pieces, dim=2)
                self.log_info(f"G39 prefix-stable control VAE used block {causal_block}")
"""
assert source.count(encode_needle) == 1
source = source.replace(encode_needle, encode_replacement)

store_needle = """        batch.extra[EXTRA_CONTROL_LATENT] = latent
        batch.extra[EXTRA_TEXT_IDS] = text_ids
"""
store_replacement = """        batch.extra[EXTRA_CONTROL_LATENT] = latent
        # G39 photography retake.  The same first RGB frame is encoded once and
        # supplied as clean history to both members of the causal pair.
        pinned_path = os.environ.get("G39_PINNED_RGB")
        if pinned_path and batch.seed == 9653903:
            rgb = iio.imread(pinned_path, index=0)
            if rgb.shape[-1] == 4:
                rgb = rgb[..., :3]
            rgb = torch.from_numpy(np.asarray(rgb).copy()).permute(2, 0, 1).unsqueeze(1)
            rgb = TF.resize(rgb, [geometry.height, geometry.width], antialias=True)
            pin = encode_control_latent(
                self.vae, rgb.to(torch.uint8), device=device, float32_normalization=True
            )
            if pin.shape[2] != 1:
                raise ValueError(f"Pinned RGB frame encoded to {pin.shape[2]} latent frames")
            batch.extra["g39_pinned_rgb"] = pin
        batch.extra[EXTRA_TEXT_IDS] = text_ids
"""
assert source.count(store_needle) == 1
source = source.replace(store_needle, store_replacement)

history_needle = """        history: list[KVPair] | None = None
        latents: list[torch.Tensor] = []
"""
history_replacement = """        history: list[KVPair] | None = None
        pinned = batch.extra.get("g39_pinned_rgb")
        if pinned is not None:
            history = self._commit(
                context,
                history,
                pinned.to(device=device, dtype=context.dtype),
                frame_start=0,
                keep_entries=self.history_profile.entries_after_rgb_commit(),
            )
            self.log_info("G39 committed one pinned clean RGB history frame")
        latents: list[torch.Tensor] = []
"""
assert source.count(history_needle) == 1
source = source.replace(history_needle, history_replacement)
source = source.replace("import json\n", "import json\nimport os\n", 1)
module = types.ModuleType(MODULE)
module.__file__ = str(source_path)
module.__package__ = MODULE.rpartition(".")[0]
module.__spec__ = importlib.util.spec_from_file_location(MODULE, source_path)
sys.modules[MODULE] = module
exec(compile(source, str(source_path), "exec"), module.__dict__)

if __name__ == "__main__":
    from sglang.cli.main import main

    raise SystemExit(main())
