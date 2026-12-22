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

# Process-local injection only, for a dedicated single-request research worker.
class GuidedLoader(mach.SourceFileLoader):
    def exec_module(self,module):
        source=self.get_source(module.__name__)
        if module.__name__.endswith('.visual_encoding'):
            key='                self._encode_target_keyframes(batch, plan)'
            hook='\n                import guidance\n                guidance.capture(self)'
        else:
            point="            fk = positive.forward_kwargs("
            if source.count(point)!=1:raise RuntimeError('Non-unique model step')
            source=source.replace(point,"            import guidance\n            guidance.begin(model,positive.img_target_seq_idx,step)\n"+point)
            key='                video_target = video_rows[video_target_slice]'
            hook='\n                import guidance\n                guidance.constrain(video_target,mv_video_t,s_v,step,num_steps)'
        if source.count(key)!=1: raise RuntimeError('Incompatible SGLang stages')
        exec(compile(source.replace(key,key+hook),self.path,'exec'),module.__dict__)
class GuidanceImport:
    def find_spec(self,fullname,path,target=None):
        if fullname.endswith(('.minimax_h3.stages.visual_encoding','.minimax_h3.denoise_loop')):
            spec=mach.PathFinder.find_spec(fullname,path,target)
            if spec:spec.loader=GuidedLoader(fullname,spec.origin)
            return spec
sys.meta_path.insert(0,GuidanceImport())
