"""Remove unsupported islands at the first loss of an edge path to a glazing channel."""
from collections import defaultdict
import numpy as np

def detach(data):
    release=data['side_piece_release_frame']
    state=data['side_piece_state']
    panel=data['side_piece_panel']
    polygons=data['side_piece_rest_local']
    network=defaultdict(set)
    channel=set()
    edge=defaultdict(list)
    for i,poly in enumerate(polygons):
        outline=np.round(poly[:int(data['side_piece_vertex_count'][i])//2,1:].astype('d'),4)
        for a,b in zip(outline,np.roll(outline,-1,axis=0)):
            edge[panel[i],tuple(sorted([tuple(a),tuple(b)]))].append(i)
    for ids in edge.values():
        if len(ids)==1:channel.update(ids)
        else:
            assert len(ids)==2
            a,b=ids;network[a].add(b);network[b].add(a)
    changed={}
    for frame in np.unique(release[release>=0]):
        attached=set(np.flatnonzero(state[frame]==1))
        frontier=attached & channel
        unseen=attached-frontier
        while frontier:
            frontier=set().union(*(network[i] for i in frontier)) & unseen
            unseen-=frontier
        for i in unseen:
            changed[int(i)]=int(frame)
            state[frame:,i]=2
            release[i]=frame
            # The render adapter takes the current triangle and its instantaneous
            # vehicle velocity at separation. The parent track is never redrawn.
    return changed

if __name__=='__main__':
    from pathlib import Path
    import json
    root=Path(__file__).resolve().parents[2]
    with np.load(root/'structure/glass-120hz.npz') as f:
        data={k:f[k] for k in ('side_piece_release_frame','side_piece_state','side_piece_panel','side_piece_rest_local','side_piece_vertex_count')}
    changed=detach(data)
    assert changed and not detach(data)
    d=dict(detached=changed,count=len(changed),remain=int((data['side_piece_release_frame']<0).sum()))
    print(d)
    (root/'evidence/channels.json').write_text(json.dumps(d,indent=2)+'\n')
