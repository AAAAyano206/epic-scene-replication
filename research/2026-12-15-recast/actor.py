"""Produce directed Mandarin dialogue takes. Offline, stock synthetic voices only."""
import sys
sys.modules["kernels"]=None  # avoid loading the shared installation's optional HF extension
import argparse, json, hashlib, random, time, os, csv
from pathlib import Path
import torch, numpy as np, soundfile as sf
from qwen_tts import Qwen3TTSModel
pa=argparse.ArgumentParser()
pa.add_argument('schedule')
pa.add_argument('output')
pa.add_argument('--batch',type=int,default=5)
pa.add_argument('--seed',type=int,default=120161)
pa.add_argument('--model',default='./custom')
args=pa.parse_args()
d=Path(args.output)
d.mkdir(parents=True,exist_ok=True)
takes=list(csv.DictReader(open(args.schedule),delimiter='\t'))
assert len(set(t['id'] for t in takes))==len(takes)
torch.set_num_threads(2)
m=Qwen3TTSModel.from_pretrained(args.model, device_map='cuda:0',dtype=torch.bfloat16,attn_implementation='sdpa')
for n in range(0,len(takes),args.batch):
 batch=takes[n:n+args.batch]
 if all((d/(x['id']+'.json')).exists() for x in batch): continue
 seed=args.seed+n
 torch.manual_seed(seed);np.random.seed(seed);random.seed(seed)
 t=time.time()
 out,rate=m.generate_custom_voice(text=[x['spoken'] for x in batch],
   speaker=[x['speaker'] for x in batch],language=['Chinese']*len(batch),
   instruct=[x['direction'] for x in batch],max_new_tokens=98,temperature=.83,top_k=35,top_p=.94,repetition_penalty=1.06)
 for x,y in zip(batch,out):
  path=d/(x['id']+'.wav')
  if (path.with_suffix('.json')).exists():continue
  sf.write(path,y,rate)
  row=dict(**x,model='Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice',batch_ids=[b['id'] for b in batch],seed=seed,rate=rate,frames=len(y),seconds=round(len(y)/rate,4),batch_wall=round(time.time()-t,2),sha256=hashlib.sha256(path.read_bytes()).hexdigest())
  path.with_suffix('.json').write_text(json.dumps(row,ensure_ascii=False,indent=2)+'\n')
  print(path.name,row['seconds'],row['batch_wall'],flush=True)
