"""Private H3 process extension. Never modify the installed library."""
import sys,os,importlib.machinery as mach,runpy
BASE=os.environ['GRIT_BASE']
runpy.run_path(os.path.join(BASE,'defaults.py'))
P='sglang.multimodal_gen.runtime.pipelines_core.stages.model_specific_stages.minimax_h3.'
class Loader(mach.SourceFileLoader):
    def get_code(self,fullname):
        path=self.get_filename(fullname)
        src=self.get_data(path).decode()
        if fullname==P+'stages.visual_encoding':
            key='                self._encode_target_keyframes(batch, plan)'
            add=key+'\n                import runway\n                runway.encode(self,plan)'
        else:
            key='    num_steps = len(sigmas_video) - 1'
            add='    import runway\n    sigmas_video,sigmas_audio=runway.initialize(video_rows,positive,sigmas_video,sigmas_audio)\n'+key
        assert src.count(key)==1
        return compile(src.replace(key,add),path,'exec')
class Finder:
    def find_spec(self,fullname,path,target=None):
        if fullname in (P+'denoise_loop',P+'stages.visual_encoding'):
            spec=mach.PathFinder.find_spec(fullname,path,target)
            if spec:spec.loader=Loader(fullname,spec.origin)
            return spec
sys.meta_path.insert(0,Finder())
