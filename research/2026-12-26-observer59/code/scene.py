"""R63 paired Cycles pass on the measured Camry shell from R51."""
from pathlib import Path
import runpy,sys,os,json
source=Path('../optical51/code').resolve()
sys.path[:0]=[str(Path(__file__).resolve().parent),str(source)]
import casing,footprint
original=casing.wheel_regions
def solve(x,f,parts,loaded):
    base,wheels=original(x,f,parts,loaded)
    dest=Path(sys.argv[sys.argv.index('--')+1])
    result,stats=footprint.swell(base,x,f,parts,wheels,gain=float(os.environ['BULGE']))
    (dest/'contact.json').write_text(json.dumps(stats,indent=1,allow_nan=False)+'\n')
    return result,wheels
casing.wheel_regions=solve
runpy.run_path(str(source/'scene.py'),run_name='__main__')
