"""G51 G2 process-local loader. Adds only RFVW wrapper to the H3 denoise helper."""
import importlib.machinery as mach, sys
DENOISE="sglang.multimodal_gen.runtime.pipelines_core.stages.model_specific_stages.minimax_h3.denoise_loop"
class Loader(mach.SourceFileLoader):
    def exec_module(self,module):
        super().exec_module(module)
        if module.__name__==DENOISE:
            import reference_first_sampling as algo
            orig=module.minimax_h3_denoise_loop
            module.minimax_h3_denoise_loop=algo.wrap_denoise_loop(orig)
            open(__import__('os').environ.get('G51_RFVW_BOOT_LOG','/tmp/g51-rfvw-boot.log'),'a').write(f'{__import__("os").getpid()} {algo.VERSION} wrapped\n')
class Finder:
    def find_spec(self,fullname,path,target=None):
        if fullname==DENOISE:
            spec=mach.PathFinder.find_spec(fullname,path,target)
            if spec is not None and isinstance(spec.loader,mach.SourceFileLoader): spec.loader=Loader(fullname,spec.origin)
            return spec
        return None
sys.meta_path.insert(0,Finder())
