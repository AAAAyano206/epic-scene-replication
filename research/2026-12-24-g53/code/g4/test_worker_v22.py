import os,sys,json,tempfile,importlib.util,hashlib
from pathlib import Path
import numpy as np, torch
H=Path(__file__).resolve().parent
def load(name,path):
 s=importlib.util.spec_from_file_location(name,path); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
new=load('jflux_v22',H/'g53_jflux_worker.py'); old=load('jflux_invalid',H/'g53_jflux_worker_invalid_v1.py')
N=32256; SEQ=37296; P=SEQ-N; W=96; STEPS=14; SEED=9653171; AP=5040
# non-identity packed target positions: text/condition/audio occupy the first P rows.
idx_v=torch.arange(P,P+N,dtype=torch.long)
class Pos: pass
class Fake:
 def __init__(self,t0,audio_t0):
  self.img_target_seq_idx=idx_v; self.video_target_slice=slice(P,None); self.audio_target_slice=slice(AP,None)
  self.t0=t0; self.audio_t0=audio_t0
def make_orig(counter):
 def orig(*args,**kwargs):
  pos=kwargs['positive']; mf=kwargs.get('model_forward'); os_fn=kwargs.get('on_step')
  vr=kwargs['initial_video_rows'].clone(); ar=kwargs['initial_audio_rows'].clone(); target=vr[pos.video_target_slice]
  for step in range(STEPS):
   xb=torch.full((SEQ,W),7.25,dtype=torch.float32); xb[idx_v]=target.clone()
   prefix_before=xb[:P].clone(); fk={'x':[xb]}
   va=mf(kwargs.get('model'),fk,step) if mf else None
   counter.setdefault('prefix_unchanged_during_forward',[]).append(bool(torch.equal(prefix_before,xb[:P])))
   # Original native update: every target row would change slightly; selected rows react to forced forward input.
   target.add_(0.001 + 0.1*xb[idx_v])
   ar[pos.audio_target_slice].add_(0.002)
   if os_fn: os_fn(step,vr,ar)
  return vr,ar
 return orig
def sha_t(x): return hashlib.sha256(x.detach().float().contiguous().numpy().tobytes()).hexdigest()
def run(mod,ctl,initial,audio0):
 cp=H/f'_ctl_test_{mod.VERSION}.json'; cp.write_text(json.dumps(ctl)); os.environ[mod.CONTROL_ENV]=str(cp)
 counter={}; wrap=mod.wrap_denoise_loop(make_orig(counter)); pos=Fake(initial,audio0)
 out=wrap(model=lambda **kw: None,positive=pos,device=torch.device('cpu'),initial_video_rows=initial,initial_audio_rows=audio0)
 os.environ.pop(mod.CONTROL_ENV,None); return out,counter
def quiet_trash():
 pass
def setup():
 torch.manual_seed(53); tv=torch.randn(N,W)*.1; ta=torch.randn(4,W)*.1; prov=torch.randn(SEQ,W); prefix_pool=torch.arange(SEQ,dtype=torch.float32).unsqueeze(1).expand(SEQ,W)/1000
 init=torch.empty(SEQ,W); init[:P]=prefix_pool[:P]; init[P:]=tv
 ainit=torch.randn(8,W); ainit[:4]=ta
 return init,ainit,tv
init,ainit,tv=setup(); temp=Path(tempfile.mkdtemp(prefix='g53-jflux-test-'))
dirs=np.zeros((N,W),dtype=np.float32); rr=np.array([0,1008*13,1008*14,1008*15,1008*16,1008*17+5,1008*20+1,1008*24+3]); dirs[rr]=np.random.RandomState(1).randn(len(rr),W).astype(np.float32)*.2
dp=temp/'direction.npz'; np.savez(dp,directions=dirs)
t0=time0=None
# Baseline record: produce a genuine same-seed trace under the exact fake layout.
rec={'mode':'record','seed':SEED,'arm':'g1-base','request_id':'g53-g1-base-s1','trace':str(temp/'base.pt'),'log':str(temp/'rec.jsonl')}
baseline_rec,c1=run(new,rec,init,ainit); tr=torch.load(temp/'base.pt',weights_only=False); base=tr['states'][-1]
basehash=tr['initial_hash']; assert basehash==sha_t(init[P:])
# Correct repaired run.
ctl={'mode':'jflux','seed':SEED,'arm':'g4-jflux-v22-exp-test','request_id':'g53-g4-jflux-test','direction':str(dp),'gain':1.0,'base_trace':str(temp/'base.pt'),'base_trace_request_id':'g53-g1-base-s1','log':str(temp/'new.jsonl')}
out,c2=run(new,ctl,init,ainit); post=out[0][P:]
changed=(post-base).abs().max(1).values>0; sel=torch.zeros(N,dtype=torch.bool); sel[rr]=True
rec_new=[json.loads(x) for x in open(temp/'new.jsonl')]
fev=[x for x in rec_new if x.get('stage')=='forward_force']; oev=[x for x in rec_new if x.get('stage')=='on_step_lock']; final=rec_new[-1]
checks={}
checks['nonidentity_idx']=bool(idx_v.min().item()==P and not torch.equal(idx_v,torch.arange(N)))
checks['idx_unique_in_range']=bool(torch.unique(idx_v).numel()==N and idx_v.max()<SEQ)
checks['prefix_sentinel_exact_every_forward']=all(c2['prefix_unchanged_during_forward']) and len(c2['prefix_unchanged_during_forward'])==STEPS
checks['forced_only_at_mapped_selected_positions']=all(x['packed_ix_min']==int(P+rr.min()) and x['packed_ix_max']==int(P+rr.max()) and x['forced_rows_gt_1e-6']==len(rr) and x['packed_ix_is_identity']==False for x in fev)
checks['audio_target_locked_exact_all_steps']=all(x['audio_locked_exact'] for x in oev)
checks['nonselected_rows_exact_all_steps']=all(x['post_unselected_changed_gt1e-6']==0 and x['post_unselected_maxabs']==0.0 for x in oev)
checks['selected_native_update_preserved']=bool(final['jflux_native_sel_l2_sum']>0 and final['jflux_post_sel_l2_last']>0 and torch.equal(post[sel],out[0][P:][sel])) and all(x['native_preserved'] for x in oev)
checks['final_changed_rows_equal_selected']=bool(torch.equal(changed,sel))
checks['all_steps14_recorded']=bool(len(fev)==STEPS and len(oev)==STEPS and final.get('ok') is True)
# rejections
def expect_reject(label,ctl2,init2,ainit2):
 try: run(new,ctl2,init2,ainit2)
 except Exception as e: return {'rejected':True,'error':repr(str(e))[:180]}
 return {'rejected':False,'error':None}
ctl_badseed=dict(ctl); ctl_badseed['seed']=9653172
ctl_badid=dict(ctl); ctl_badid['base_trace_request_id']='g53-g1-base-s2'
init_bad=init.clone(); init_bad[P]+=0.25
checks['wrong_seed_rejected']=expect_reject('wrongseed',ctl_badseed,init,ainit)['rejected']
checks['wrong_trace_id_rejected']=expect_reject('wrongid',ctl_badid,init,ainit)['rejected']
checks['wrong_initial_hash_rejected']=expect_reject('wronginitial',ctl,init_bad,ainit)['rejected']
bad_dir=temp/'badshape.npz'; np.savez(bad_dir,directions=np.zeros((N-1,W),dtype=np.float32)); ctl_badshape=dict(ctl); ctl_badshape['direction']=str(bad_dir)
checks['wrong_direction_shape_rejected']=expect_reject('badshape',ctl_badshape,init,ainit)['rejected']
init_wrong_len=init[:P+N-1008].clone(); checks['wrong_initial_target_count_rejected']=expect_reject('wronglen',ctl,init_wrong_len,ainit)['rejected']
# Invalid predecessor: local rows hit prefix text/condition/audio tail, and no jflux on_step lock.
ctl_old={'mode':'jflux','seed':SEED,'arm':'invalid-v1','request_id':'invalid-v1','direction':str(dp),'gain':1.0,'log':str(temp/'old.jsonl')}
old_out,cold=run(old,ctl_old,init,ainit); old_rec=[json.loads(x) for x in open(temp/'old.jsonl')]; old_final=old_rec[-1]
old_changed=(old_out[0][P:]-base).abs().max(1).values>0
checks['invalid_v1_touched_prefix_not_target']=bool(cold['prefix_unchanged_during_forward'][0]==False and old_final.get('jflux_rows')==len(rr))
checks['invalid_v1_on_step_has_no_jflux_lock']=not any(x.get('stage')=='on_step_lock' for x in old_rec)
checks['invalid_v1_leaks_unselected_target_rows']=int((old_changed & ~sel).sum().item())>0
# Save public-safe result only (no temp paths).
res={'schema':'g53-jflux-v22-worker-tests/1','tensor_shapes':{'packed_seq_len':SEQ,'target_rows':N,'prefix_rows_text_audio_cond_etc':P,'row_width':W,'steps':STEPS},'fake_idx_v_first_last':[int(idx_v[0]),int(idx_v[-1])],'idx_v_is_identity':False,'selected_local_rows':rr.tolist(),'selected_packed_ix':(idx_v[rr]).tolist(),'expected_difference_rows':len(rr),'observed_final_changed_rows':int(changed.sum()),'observed_final_unchanged_rows':int((~changed).sum()),'all_checks_pass':bool(all(checks.values())),'checks':checks,'wrong_run_evidence':{'version':old.VERSION,'touched_positions_during_forward_first':int(torch.nonzero(cold['prefix_unchanged_during_forward'][0]==False).numel()) if False else 'prefix_rows_modified','raw_final_changed_target_rows':int(old_changed.sum()),'raw_final_changed_unselected_target_rows':int((old_changed & ~sel).sum().item()),'raw_changed_row_indices':torch.nonzero(old_changed).flatten().tolist()[:30],'selected_row_indices':rr.tolist(),'debug_diff_l2':float((old_out[0][P:]-base)[rr].norm()),'note':'The invalid predecessor was stopped before decoding; these are deterministic toy counterexample statistics only, not generated video.'}}
(H/'worker-v22-tests.json').write_text(json.dumps(res,indent=1)); print(json.dumps(res,indent=1))
