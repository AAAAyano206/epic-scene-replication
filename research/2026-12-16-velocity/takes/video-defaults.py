"""Private process-only interop for optional image experiments on video sampling params."""
import sys
import importlib.machinery as mach
class Loader(mach.SourceFileLoader):
    def exec_module(self,module):
        super().exec_module(module)
        cls=module.MiniMaxH3SamplingParams
        for k,x in dict(h3_motion_mode=None,h3_experiment=None,h3_branch_at=None,h3_experiment_key=None,h3_structure_alpha=0.,h3_color_alpha=None,h3_motion_layer=25,h3_motion_alpha=1.).items():
            if not hasattr(cls,k):
                setattr(cls,k,x)
        print('Enabled empty defaults for optional H3 experiments in private video worker',flush=True)
class VideoCompatibility:
    def find_spec(self,fullname,path,target=None):
        if fullname=='sglang.multimodal_gen.configs.sample.minimax_h3':
            spec=mach.PathFinder.find_spec(fullname,path,target)
            if spec:spec.loader=Loader(fullname,spec.origin)
            return spec
sys.meta_path.insert(0,VideoCompatibility())
