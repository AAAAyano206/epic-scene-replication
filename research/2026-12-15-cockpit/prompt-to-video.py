"""One prompt to one six-second windshield shot on already provisioned H3 workers.

The one-shot pilot is intentionally independent of the Tide Line edit or any shot IDs.
Operator environment: H3_SSH (verified host alias), H3_STILL_PORT, H3_VIDEO_PORT,
optional H3_SOCKET for an existing connection. No remote daemon is started.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import subprocess as sp
import sys

REMOTE = r"""
import base64, hashlib, json, pathlib, shutil, sys, tempfile, time, urllib.request as net
q=json.loads(sys.stdin.buffer.read())
def emit(**event):
    print(json.dumps(dict(event,at=time.time())),flush=True)
def call(port, route, body=None, timeout=90, binary=False):
    data=json.dumps(body).encode() if body is not None else None
    req=net.Request('http://127.0.0.1:%d%s'%(port,route),data,{'Content-Type':'application/json'})
    with net.urlopen(req,timeout=timeout) as f:
        return f.read() if binary else json.load(f)
for port in [q['still'],q['video']]:
    call(port, '/health',timeout=10,binary=True)
with tempfile.TemporaryDirectory(prefix='shot-') as d:
    image=pathlib.Path(d)/'first.png'
    emit(stage='image-request')
    r=call(q['still'],'/v1/images/generations',q['image_request'],timeout=600)
    image.write_bytes(base64.b64decode(r['data'][0]['b64_json']))
    emit(stage='image',sha256=hashlib.sha256(image.read_bytes()).hexdigest(),data=base64.b64encode(image.read_bytes()).decode())
    job=q['video_request']
    job['conditions']=[dict(type='image',role='keyframe',frame_index=0,uri=image.as_uri())]
    emit(stage='video-request')
    ident=call(q['video'],'/v1/videos',job,timeout=600)['id']
    emit(stage='receipt',job=ident)
    end=time.monotonic()+1800
    while time.monotonic()<end:
        state=call(q['video'],'/v1/videos/'+ident)['status']
        if state=='completed':break
        if state=='failed':raise RuntimeError('Video failed, check existing job')
        time.sleep(4)
    else:raise TimeoutError('Check the acknowledged job before retrying')
    movie=call(q['video'],'/v1/videos/'+ident+'/content',timeout=300,binary=True)
    emit(stage='video',sha256=hashlib.sha256(movie).hexdigest(),data=base64.b64encode(movie).decode())
"""
def direct(text):
    if not text.strip():raise ValueError('empty prompt')
    right=bool(re.search(r'右舵|右驾|right[- ]hand drive|\bRHD\b',text,re.I))
    left=bool(re.search(r'左舵|左驾|left[- ]hand drive|\bLHD\b',text,re.I))
    if left and right:raise ValueError('One driving side per windshield shot')
    driver,passenger=('LEFT','RIGHT') if right else ('RIGHT','LEFT')
    geometry=(f'Exterior camera braced on the hood looking back through a real two-seat car windshield. '
              f'Occupant and the only steering wheel together in the {driver} half of the image, '
              f'next to the {driver} edge of the windshield. Empty passenger bucket seat with visible headrest '
              f'on the {passenger} of the frame, rearview mirror and console BETWEEN the two seats. '
              f'Conventional {"right" if right else "left"}-hand drive. Shoulder belt, real doors and pillars.')
    frame=f'Unretouched live-action thriller still. {text} {geometry} Natural skin, practical lighting, 35mm cinema, no titles, no watermarks.'
    motion=f'{text} Single uninterrupted real-time car-rig shot. Keep the first-frame identity, correct wheel and occupant on the {driver} side of the frame, empty passenger seat on the {passenger}. Real moving scenery, natural breath, blinking and suspension vibration. Production vehicle sound, no cuts, no score, no captions.'
    seed=int(hashlib.sha256(text.encode()).hexdigest()[:7],16)
    return dict(prompt=text,drive='right' if right else 'left',
        image_request=dict(model='MiniMaxAI/MiniMax-H3-Image',prompt=frame,size='1344x768',min_generation_area=1032192,
                           quality='lossless',seed=seed,generator_device='cpu',response_format='b64_json',output_format='png'),
        video_request=dict(model='MiniMaxAI/MiniMax-H3',prompt=motion,seconds=6,task='fl2va',
             target=dict(short_edge=768,aspect_ratio='16:9',duration_seconds=6.0),num_outputs_per_prompt=1,
             quality='exact',num_inference_steps=4,flow_shift=12.0,audio_flow_shift=3.0,seed=seed+1))
def submit(folder,plan):
    import base64,shlex
    port1,port2=int(os.environ['H3_STILL_PORT']),int(os.environ['H3_VIDEO_PORT'])
    host=os.environ['H3_SSH']
    assert 0<port1<65536 and 0<port2<65536 and port1!=port2
    cmd=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=12']
    if os.environ.get('H3_SOCKET'):cmd+=['-S',os.environ['H3_SOCKET']]
    cmd+=['--',host,'python3 -c '+shlex.quote(REMOTE)]
    # Test readiness before creating a submission record. A failed preflight sends no jobs.
    check = ('import urllib.request as u;'
             f'[u.urlopen("http://127.0.0.1:%d/health"%p,timeout=10).read() for p in [{port1},{port2}]]')
    sp.run([*cmd[:-1], 'python3 -c '+shlex.quote(check)],check=True)
    log=folder/'events.jsonl'
    with log.open('x') as f, sp.Popen(cmd,stdin=sp.PIPE,stdout=sp.PIPE) as job:
        job.stdin.write(json.dumps(dict(plan,still=port1,video=port2)).encode())
        job.stdin.close()
        for raw in job.stdout:
            event=json.loads(raw)
            data=event.pop('data',None)
            if data:
                media=base64.b64decode(data,validate=True)
                assert hashlib.sha256(media).hexdigest()==event['sha256']
                (folder/('first.png' if event['stage']=='image' else 'raw.mp4')).write_bytes(media)
            print(json.dumps(event),file=f,flush=True)
            print(event['stage'],flush=True)
        if job.wait()!=0:raise RuntimeError('Inspect existing receipt before retry. No automatic resubmission.')
def finish(folder):
    raw=folder/'raw.mp4'
    v=folder/'film.mp4'
    ff=['ffmpeg','-loglevel','error','-nostdin','-xerror','-y','-threads','2','-filter_threads','1']
    sp.run([*ff,'-i',raw,'-t','6','-map','0:v:0','-map','0:a:0','-vf','trim=end_frame=144,setpts=PTS-STARTPTS',
        '-af','atrim=duration=6,asetpts=PTS-STARTPTS,afade=t=in:d=0.06,afade=t=out:st=5.86:d=0.14',
        '-c:v','libx264','-threads','3','-crf','15','-preset','veryfast','-pix_fmt','yuv420p',
        '-c:a','aac','-b:a','192k','-movflags','+faststart',v],check=True)
    streams=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries',
        'stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,duration','-of','json',v]))['streams']
    assert len(streams)==2 and streams[0]['r_frame_rate']=='24/1' and int(streams[0]['nb_frames'])==144
    assert all(abs(float(s['duration'])-6)<.025 for s in streams)
    sp.run([*ff,'-i',v,'-f','null','-'],check=True)
    sp.run([*ff,'-i',v,'-vf','select=eq(n\\,0)+eq(n\\,36)+eq(n\\,72)+eq(n\\,108)+eq(n\\,143),scale=320:-2,tile=5x1','-frames:v','1',folder/'review.jpg'],check=True)
    result=dict(streams=streams,sha256=hashlib.sha256(v.read_bytes()).hexdigest(),technical='pass',visual='requires-agent-review')
    (folder/'technical.json').write_text(json.dumps(result,indent=2)+'\n')
    print(v)
if __name__=='__main__':
    cli=argparse.ArgumentParser(description='以一句描述生成六秒前风挡驾驶镜头')
    cli.add_argument('prompt')
    cli.add_argument('--plan-only',action='store_true')
    args=cli.parse_args()
    plan=direct(args.prompt)
    if args.plan_only:
        print(json.dumps(plan,indent=2,ensure_ascii=False))
        sys.exit()
    folder=Path(__file__).resolve().parent/'outputs'/'prompt'/hashlib.sha256(args.prompt.encode()).hexdigest()[:16]
    folder.mkdir(parents=True,exist_ok=True)
    if (folder/'events.jsonl').exists():
        if not (folder/'raw.mp4').exists():raise SystemExit('Pending job. Check events.jsonl before retrying.')
        log=list(map(json.loads,(folder/'events.jsonl').read_text().splitlines()))
        assert log[-1]['stage']=='video' and log[-1]['sha256']==hashlib.sha256((folder/'raw.mp4').read_bytes()).hexdigest()
        assert json.loads((folder/'plan.json').read_text())==plan
    else:
        (folder/'plan.json').write_text(json.dumps(plan,indent=2,ensure_ascii=False)+'\n')
        print(folder,flush=True)
        submit(folder,plan)
    finish(folder)
