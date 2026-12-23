"""Independent solver controls. No media, no fitting to output pixels."""
import json,os,sys
from concurrent.futures import ProcessPoolExecutor
from world import run
def trial(args):
    return {'input':args, 'result':run(*args)}
if __name__=='__main__':
    inputs=[(x,3.8,.49,1.) for x in (0,8000,16000,24000,32000,39000,44000,49000,55000,60000,65000,70000)]
    inputs.extend([(49000,3.8,x,1.) for x in (.44,.54)])
    inputs.extend([(49000,3.8,.49,x) for x in (.90,1.1)])
    with ProcessPoolExecutor(4) as pool:
        items=list(pool.map(trial,inputs))
    print(json.dumps(items,indent=2))
