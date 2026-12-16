"""Ingest each complete, checksum-confirmed job at most once. No access details in reports."""
from pathlib import Path
import json,hashlib,re,shutil,subprocess as sp
from conditions import base,params
repo=base.parents[1]
folder=repo/'.runtime/blackbox'
media=base/'outputs'
logs=base/'logs'
def digest(f):
    with f.open('rb') as fd:return hashlib.file_digest(fd,'sha256').hexdigest()
def write(file,content):
    if file.exists():assert json.loads(file.read_text())==content, file
    else:file.write_text(json.dumps(content,indent=2,ensure_ascii=False)+'\n')
def copy(raw,dest,sha):
    assert digest(raw)==sha
    if not dest.exists():shutil.copyfile(raw,dest)
    assert digest(dest)==sha
def info(file):
    return json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type,nb_frames,width,height,r_frame_rate,duration,codec_name','-of','json',file]))['streams']
def ingest(n,still,video,record):
    start=media/'frames'/('sprint.png' if n=='crossrail' else 'bowls.png' if n=='table' else f'{n}.png')
    out=media/'takes'/f'{n}.mp4'
    copy(still,start,record['image_sha256'])
    copy(video,out,record['sha256'])
    s=info(out)
    assert [s[0]['width'],s[0]['height'],s[0]['r_frame_rate']]==[1344,768,'24/1']
    assert int(s[0]['nb_frames'])>=144
    rec=dict(record,model='MiniMaxAI/MiniMax-H3',backend='SGLang',state='success',steps=4,**params(n),streams=s)
    write(logs/f'{n}.json',rec)
    print(n,'video',s[0]['nb_frames'])
def collect():
    catalog=json.loads((base/'camera.json').read_text())
    starts={}
    for line in (folder/'still.out').read_text().splitlines():
        name,seed,stamp,result=line.split()
        if result!='start' and not (folder/(name+'.png')).is_file(): continue
        assert name in catalog and catalog[name]['image_seed']==int(seed)
        if result=='start':
            assert name not in starts
            starts[name]=int(stamp)
            continue
        image=media/'frames'/f'{name}.png'
        copy(folder/image.name,image,result)
        rec=dict(model='MiniMaxAI/MiniMax-H3-Image',size=[1344,768],image_seed=int(seed),
            run_seconds=int(stamp)-starts[name],sha256=result,prompt_sha256=digest(base/'prompts'/f'{name}-image.txt'))
        write(logs/f'{name}-image.json',rec)
        path=folder/f'{name}.motion'
        if path.exists() and len(path.read_text().splitlines())==2:
            first,last=path.read_text().splitlines()
            a,b,c,d=first.split()
            x,y,z,h=last.split()
            assert a==x==name and b==y and int(b)==catalog[name]['video_seed'] and d=='start'
            job=(folder/f'{name}.receipt').read_text().splitlines()[0].split()[-1]
            assert re.fullmatch('[0-9a-f-]{36}',job)
            ingest(name,image,folder/f'{name}.mp4',dict(prompt_id=job,seed=int(b),submitted=int(c),
              run_seconds=int(z)-int(c),sha256=h,image_sha256=result,prompt_sha256=digest(base/'prompts'/f'{name}.txt')))
    for name in ('crossrail','table'):
        path=folder/f'{name}.motion'
        if not path.is_file():continue
        first,last=path.read_text().splitlines()
        a,b,c,d=first.split()
        x,y,z,h=last.split()
        assert a==x==name and b==y and int(b)==catalog[name]['video_seed'] and d=='start'
        job=(folder/f'{name}.receipt').read_text().splitlines()[0].split()[-1]
        assert re.fullmatch('[0-9a-f-]{36}',job)
        image=folder/('sprint.png' if name=='crossrail' else 'bowls.png')
        ingest(name,image,folder/f'{name}.mp4',dict(prompt_id=job,seed=int(b),submitted=int(c),
              run_seconds=int(z)-int(c),sha256=h,image_sha256=digest(image),prompt_sha256=digest(base/'prompts'/f'{name}.txt')))
if __name__=='__main__':collect()
