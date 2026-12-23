"""Patch an isolated Cosmos source tree for micro-causal control attention.

The pinned Transfer rollout commits a full four-latent-frame control chunk
before it generates any RGB frame in that chunk.  A changed future control can
therefore affect earlier RGB frames.  This experiment keeps the model weights,
sampler and history policy frozen, but commits and denoises one or two latent
frames at a time for two reserved experiment seeds.
"""
from pathlib import Path
import sys


path = Path(sys.argv[1])
source = path.read_text()
needle = """        for chunk_start, chunk_end in iter_ar_chunk_ranges(
            0, target_frame, manifest.chunk_size
        ):
"""
replacement = """        # G39 bounded causal intervention.  The experiment seeds select a
        # smaller attention block without modifying weights, noise, control pixels,
        # history retention, or decoded output pixels.
        causal_block = {9653901: 1, 9653902: 2}.get(seed, manifest.chunk_size)
        chunk_ranges = (
            (start, min(start + causal_block, target_frame))
            for start in range(0, target_frame, causal_block)
        )
        for chunk_start, chunk_end in chunk_ranges:
"""
assert source.count(needle) == 1
source = source.replace(needle, replacement)
compile(source, str(path), "exec")
path.write_text(source)
print(path)
