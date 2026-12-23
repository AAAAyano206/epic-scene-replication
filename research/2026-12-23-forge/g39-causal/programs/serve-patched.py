"""Launch SGLang with one isolated Cosmos Transfer module patched in memory."""
from pathlib import Path
import importlib.util
import os
import sys
import types


MODULE = "sglang.multimodal_gen.runtime.pipelines_core.stages.model_specific_stages.cosmos3_simulation.transfer"
base = Path(os.environ["SGLANG_SOURCE"])
source_path = base / Path(*MODULE.split(".")).with_suffix(".py")
source = source_path.read_text()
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
module = types.ModuleType(MODULE)
module.__file__ = str(source_path)
module.__package__ = MODULE.rpartition(".")[0]
module.__spec__ = importlib.util.spec_from_file_location(MODULE, source_path)
sys.modules[MODULE] = module
exec(compile(source, str(source_path), "exec"), module.__dict__)

if __name__ == "__main__":
    from sglang.cli.main import main

    raise SystemExit(main())
