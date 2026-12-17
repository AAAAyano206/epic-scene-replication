"""Low-disk batch grading for the native 120 fps negative. Run once per reel."""
from pathlib import Path
import json,os,subprocess as sp,sys,time
root=Path(sys.argv[1]).resolve()
here=Path(__file__).resolve().parent
metadata=json.loads((root/'sweep.json').read_text())
frames=metadata['frames']
assert [x['frame'] for x in frames]==list(range(6098,6655))
def complete(i):
    p=root/'linear'/f'{i:06d}.out'
    return p.exists() and p.stat().st_size==1920*840*8
for a in range(6098,6655,72):
    b=min(a+72,6655)
    deadline=time.monotonic()+3000
    while not all(complete(i) for i in range(a,b)):
        if time.monotonic()>deadline:raise TimeoutError(a)
        time.sleep(4)
    sp.run([sys.executable,here/'resolve.py',root,str(a),str(b)],check=True)
    env=dict(os.environ,JPEG='1',EV='.78',PYTHONPATH='')
    sp.run([env['B'],'-b','--factory-startup','-t','4','--python-exit-code','1','-P',here/'grade_blender.py','--',root/'resolved',root/'resolvejpg'],env=env,check=True,stdout=sp.DEVNULL)
    for i in range(a,b):assert (root/'resolvejpg'/f'{i:04d}.jpg').stat().st_size>12000
    for i in range(a,b):(root/'resolved'/f'{i:06d}.out').unlink()
    print(f'GRADED {a}..{b-1}',flush=True)
