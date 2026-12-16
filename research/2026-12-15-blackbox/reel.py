"""Extract a continuous section without moving or re-dubbing cuts."""
from finish import HERE,ROOT,RUNTIME,gfx_inventory,load_dialogue,subtitle_layer,source_probe,render_shot,mux_video,verify
from pathlib import Path
import json,sys
cache=RUNTIME/'shots';cache.mkdir(parents=True,exist_ok=True)
rows=json.loads((HERE/'edit.json').read_text())
dialogue=load_dialogue(HERE/'captions.tsv')
graphics=gfx_inventory(HERE/'gfx')
masks={i.text:subtitle_layer(i.text) for i in dialogue}
if __name__=='__main__':
    start,end=int(sys.argv[1]),int(sys.argv[2]);selected=rows[start-1:end]
    dest=HERE/'outputs'/(sys.argv[3]+'.mp4')
    parts=[]
    for k,row in enumerate(selected,start):
        src=ROOT/row['source']
        path,status=render_shot(k,row,source_probe(src),dialogue,masks,graphics,cache)
        parts.append(path)
    a=selected[0]['at']/24
    m=sum(r['frames'] for r in selected)
    mux_video(parts,HERE/'outputs/mix.wav',dest,RUNTIME,a,m/24)
    meta=verify(dest,m,m/24,(1920,900))
    meta.update(first_shot=start,last_shot=end,start_s=a)
    (HERE/'logs'/(sys.argv[3]+'.json')).write_text(json.dumps(meta,indent=2)+'\n')
    print(dest,m,round(m/24,2))
