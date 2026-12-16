"""Use the frozen V4 per-shot compositor on the V5 edit, without touching V4 files."""
from pathlib import Path
import os,sys,csv,json,shutil,argparse
b=Path(__file__).resolve().parent;root=b.parents[1]
u=root/'.runtime/recast';old=b.parent/'2026-12-15-blackbox'
sys.path.insert(0,str(old))
import finish as f
import graphics as g
f.HERE=b;f.OUTPUTS=b/'outputs';f.LOGS=b/'logs';f.RUNTIME=u
orig=f.grade_filter
def grade(n):
    if n==201:return 'curves=red=0/0 0.3/0.14 0.6/0.31 1/0.70:green=0/0 0.3/0.20 0.6/0.40 1/0.79:blue=0/0.01 0.3/0.27 0.6/0.52 1/0.84,eq=contrast=1.04:saturation=.86'
    if n==202:return 'curves=red=0/0 0.3/0.19 0.6/0.46 1/0.84:green=0/0 0.3/0.24 0.6/0.50 1/0.91:blue=0/0.01 0.3/0.32 0.6/0.57 1/0.99,eq=contrast=1.035:saturation=.85'
    if n==203:return 'eq=contrast=1.03:brightness=-0.016:saturation=.84, colorbalance=rm=-.03:bm=.015:rh=-.035:bh=.027'
    return orig(n)
f.grade_filter=grade
def graphics():
    g.ROOT=b;g.OUT=u/'gfx';g.META=b/'logs/graphics';g.DIALOGUE_WAV=b/'outputs/dialogue.wav'
    for d in (g.OUT,g.META):d.mkdir(parents=True,exist_ok=True)
    rows=list(csv.DictReader((b/'captions.tsv').open(),delimiter='\t'))
    g.SPEECH={k:[(float(r['start']),float(r['end'])) for r in rows if r['role']==role and 140<float(r['start'])<156] for k,role in [('car','父'),('pit','灰')]}
    for fn in (g.render_three_years,g.render_impact_black,g.render_incident_file,g.render_title,g.render_recorder_backup,g.render_pier_deadline,g.render_two_tracks,g.render_live_reveal):fn()
    g.create_preview()
    gfx=f.gfx_inventory(g.OUT)
    assert sorted(gfx)==sorted(x for r in g.RANGES.values() for x in r)
    print(len(gfx),'title, recorder, date and report graphics')
def reel(start,end,name):
    parts=json.loads((b/'edit.json').read_text());selected=parts[start-1:end]
    dialogue=f.load_dialogue(b/'captions.tsv')
    graphics=f.gfx_inventory(u/'gfx')
    masks={i.text:f.subtitle_layer(i.text) for i in dialogue}
    cache=u/'shots';cache.mkdir(exist_ok=True)
    out=f.OUTPUTS/(name+'.mp4')
    paths=[]
    for k,row in enumerate(selected,start):
        path,_=f.render_shot(k,row,f.source_probe(root/row['source']),dialogue,masks,graphics,cache)
        paths.append(path)
    a=selected[0]['at']/24;n=sum(r['frames'] for r in selected)
    f.mux_video(paths,b/'outputs/mix.wav',out,u,a,n/24)
    meta=f.verify(out,n,n/24,(1920,900))
    meta.update(first_shot=start,last_shot=end,start_s=a)
    (f.LOGS/(name+'.json')).write_text(json.dumps(meta,indent=2)+'\n')
    print(name,n,a,n/24)
def feature():
    f.build(argparse.Namespace(edit=b/'edit.json',dialogue=b/'captions.tsv',gfx=u/'gfx',audio=b/'outputs/mix.wav',runtime=u,partial=None))
    for s in ('','-screen'):
        (f.OUTPUTS/('second-track'+s+'.mp4')).replace(f.OUTPUTS/('recast'+s+'.mp4'))
if __name__=='__main__':
    if 'graphics' in sys.argv:graphics()
    if 'feature' in sys.argv:feature()
    if sys.argv[1]=='reel':reel(int(sys.argv[2]),int(sys.argv[3]),sys.argv[4])
