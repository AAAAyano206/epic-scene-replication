"""Account for each car's handedness both from outside and across shot boundaries."""
from examine import panel,original,base,repo
from copy import deepcopy
# Un-mirror the original through-windshield photography in the tunnel. The
# establishing rear follows it. Isolate the converging front wheels on the insert.
changes={17:dict(flip=True,top=134),32:dict(flip=True,top=136),46:dict(flip=True),
    57:dict(flip=False),58:dict(flip=True,left=186,width=1024,top=288),
    59:dict(flip=False),61:dict(flip=False),82:dict(flip=True)}
def revised():
    result=deepcopy(original)
    for i,fields in changes.items():
        result[i-1].update(fields)
    return result
if __name__=='__main__':
    panel(revised(),[17,32,46,57,58,59,60,61,82],base/'shots'/'axes.jpg',352)
