"""Clean five shutter transitions. Re-trim real adjacent handles to keep the master clock."""
from assemble import *
def locked():
    overrides=json.loads((H/'production/trim.json').read_text())
    take=[{**a,**overrides.get(a['name'],{})} for a in shots('feature')]
    rows={a['name']:a for a in take}
    def setcut(n,a,b,trim=None):
        r=rows[n]
        r.update(start=a,end=b)
        if trim is not None:r['trim']=trim
    def split(n,new,a,b,trim):
        x={**rows[n],'name':new,'start':a,'end':b,'trim':trim}
        take.insert(take.index(rows[n])+1,x)
    setcut('h053',3600,3663)
    setcut('h054',3663,3708,687)
    setcut('h059',4056,4140,17)
    setcut('h074',5160,5216,0)
    split('h074','h074b',5216,5278,58)
    setcut('h075',5278,5346,1)
    setcut('h078',5424,5495,264)
    setcut('h079',5495,5568,337)
    setcut('h080',5568,5588,412)
    setcut('h081',5588,5640,6)
    setcut('h092',6204,6226,55)
    setcut('h093',6226,6267,1062)
    setcut('h093b',6267,6332,1105)
    split('h093b','h093c',6332,6384,1172)
    assert take[0]['start']==0 and take[-1]['end']==7200
    assert all(a['end']==b['start'] for a,b in zip(take,take[1:]))
    changed={i for a in take if a['src']=='plate-c' for i in range(a['trim'],a['trim']+a['end']-a['start'])}
    assert not changed.intersection({56,57,335,336,410,411,1103,1104,1170,1171})
    prev=json.loads((H/'evidence/harbor-300-edl.json').read_text())
    assert [a for a in take if a['start']>=6384]==[a for a in prev['cut'] if a['start']>=6384]
    return take
if __name__=='__main__':
    name='harbor-print'
    audio=W/'editorial/premiere/feature.wav'
    film('feature',name,locked(),audio,{})
    target=H/'outputs'/(name+'.mp4')
    f=H/'evidence'/(name+'-edl.json')
    d=json.loads(f.read_text())
    d['dialogue']=json.loads((H/'radio/cue-300.json').read_text())
    with audio.open('rb') as src:d['mix_sha256']=hashlib.file_digest(src,'sha256').hexdigest()
    loud=sp.run(['ffmpeg','-hide_banner','-nostats','-i',str(target),'-vn','-af','ebur128=peak=true','-f','null','-'],stderr=sp.PIPE,check=True)
    d['ebu']=loud.stderr.decode().split('Summary:')[-1].split('[out#')[0].strip()
    f.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
