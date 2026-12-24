"""Private process-local import hooks for G49 QWERTY-style attention guidance.

Loaded only inside the dedicated G49 SGLang MiniMax-H3 video workers on B via
PYTHONPATH.  It does not touch on-disk SGLang/H3 sources.
"""
import importlib.machinery as mach
import sys

RUNTIME_DIT = "sglang.multimodal_gen.runtime.models.dits.minimax_h3"
VISUAL_ENCODING = (
    "sglang.multimodal_gen.runtime.pipelines_core.stages."
    "model_specific_stages.minimax_h3.stages.visual_encoding"
)


class GuidedLoader(mach.SourceFileLoader):
    def exec_module(self, module):
        if module.__name__ == VISUAL_ENCODING:
            source = self.get_source(module.__name__)
            key = "                self._encode_target_keyframes(batch, plan)"
            hook = "\n                import qwerty_guidance\n                qwerty_guidance.reset_for_request()"
            if source.count(key) != 1:
                raise RuntimeError("G49: incompatible MiniMax H3 visual_encoding stage")
            source = source.replace(key, key + hook)
            exec(compile(source, self.path, "exec"), module.__dict__)
            return
        super().exec_module(module)
        if module.__name__ == RUNTIME_DIT:
            import qwerty_guidance
            qwerty_guidance.patch_dit(module)


class GuidedImport:
    def find_spec(self, fullname, path, target=None):
        if fullname in (RUNTIME_DIT, VISUAL_ENCODING):
            spec = mach.PathFinder.find_spec(fullname, path, target)
            if spec is not None and isinstance(spec.loader, mach.SourceFileLoader):
                spec.loader = GuidedLoader(fullname, spec.origin)
            return spec
        return None


sys.meta_path.insert(0, GuidedImport())
