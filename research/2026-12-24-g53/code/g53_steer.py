#!/usr/bin/env python3
"""G53 part-causal token steering, process-local to our H3 server.

Two request modes are selected at request entry through a control JSON file:
  record : save every post-update video-target latent (CPU tensor) and the
           step-0 input rows for the same seed's reference trajectory.
  apply  : TWO independently recorded native baseline trajectories for the
           same seed: rebound (trace = clock/projection target) and norebound
           (driver = counterfactual condition). Physical residual
           D = donor - baseline is injected only on geometry-derived part/time
           rows: new = baseline + gain * mask * D. All other rows/audio are
           exact baseline. D is logged each step; zero selected driver is
           rejected. There is no self-referential raw-minus-base term.

Only this server process' imported helper is wrapped; installed files, weights,
model code, and other users' processes are untouched.  All state is private.
"""
from __future__ import annotations
import json, os, time, traceback, uuid, hashlib
from pathlib import Path

VERSION = "g53-part-causal-token-steer-v2.1.0"
CONTROL_ENV = "G53_CONTROL"
LOG_LOCK = None

def _now():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())

def _append(path, event):
    if not path: return
    try:
        p=Path(path); p.parent.mkdir(parents=True, exist_ok=True)
        with p.open('a') as f: f.write(json.dumps(event,ensure_ascii=False)+'\n')
    except Exception:
        pass

def _read_control():
    p=os.environ.get(CONTROL_ENV)
    if not p: return None
    try:
        return json.loads(Path(p).read_text())
    except Exception:
        return None

def _read_video_x(fk, torch):
    x=fk['x']
    # SGLang's forward kwargs use a one-element container for x; tolerate tensor too.
    return x[0] if isinstance(x,(list,tuple)) else x

def _read_audio_x(fk, pos):
    ax=fk.get('audio_x')
    if ax is None: return None
    return ax[0] if isinstance(ax,(list,tuple)) else ax

def wrap_denoise_loop(orig):
    def wrapped(*args, **kwargs):
        ctl=_read_control()
        mode=(ctl or {}).get('mode','off')
        if mode not in ('record','apply'):
            return orig(*args,**kwargs)
        import torch
        positive=kwargs['positive']; log=str(ctl.get('log', '/tmp/g53-steer.jsonl'))
        target_slice=positive.video_target_slice
        audio_target_slice=positive.audio_target_slice
        idx_v=getattr(positive,'img_target_seq_idx',None)
        idx_a=getattr(positive,'audio_target_seq_idx',None)
        device=kwargs.get('device')
        rec={'utc':_now(),'pid':os.getpid(),'version':VERSION,'mode':mode,'request_id':ctl.get('request_id'),'seed':ctl.get('seed'),'arm':ctl.get('arm'),'control':ctl}
        # Pre-step initial noise is an explicit kwarg of minimax_h3_denoise_loop.
        # Take the target slice of initial_video_rows only; never index fk['x'] with seq positions.
        init_tensor=kwargs.get('initial_video_rows')
        initial_hash=None
        if torch.is_tensor(init_tensor):
            initial_slice=init_tensor[positive.video_target_slice].detach().to('cpu',dtype=torch.float32).contiguous()
            initial_hash=hashlib.sha256(initial_slice.numpy().tobytes()).hexdigest()
            rec['initial_slice_sha256']=initial_hash; rec['initial_slice_shape']=list(initial_slice.shape); rec['initial_slice_absmax']=float(initial_slice.abs().max()); rec['initial_slice_l2']=float(initial_slice.norm())
        else:
            raise ValueError('G53 initial_video_rows kwarg absent: cannot certify initial noise')
        prior_forward=kwargs.get('model_forward',None)
        prior_on_step=kwargs.get('on_step',None)
        # ---- apply: load reference trace once at request entry ----
        trace=None; base_states=None; base_audios=None; weights=None
        if mode=='apply':
            trace=torch.load(ctl['trace'],map_location='cpu',weights_only=False)
            base_states=[t.to(device=device,dtype=torch.float32) for t in trace['states']]
            base_audios=[t.to(device=device,dtype=torch.float32) for t in trace['audios']]
            import numpy as np
            mz=np.load(ctl['mask'])
            w=mz['weights'].astype('float32')
            if w.ndim!=1 or int(w.shape[0])!=int(base_states[0].shape[0]):
                raise ValueError(f'G53 mask length {w.shape} != baseline target rows {tuple(base_states[0].shape)}')
            weights=torch.from_numpy(w).to(device=device,dtype=torch.float32)
            rec.update({'trace':ctl['trace'],'trace_request_id':trace.get('request_id'),'trace_seed':trace.get('seed'),'mask':ctl['mask'],'mask_sha256':ctl.get('mask_sha256'),'gain':float(ctl.get('gain',1.0)),'n_steps_trace':len(base_states),'target_rows':int(base_states[0].shape[0]),'row_width':int(base_states[0].shape[1]),'selected_rows':int((w>1e-8).sum()),'selected_rows_full':int((w>=0.999).sum()),'weight_sum':float(w.sum())})
            if int(trace.get('seed',-1))!=int(ctl.get('seed',-2)):
                raise ValueError('G53 baseline/experimental seed mismatch')
            if trace.get('initial_hash')!=initial_hash:
                raise ValueError('G53 baseline/experimental step-0 noise hash mismatch')
            driver=torch.load(ctl['driver'],map_location='cpu',weights_only=False)
            donor_states=[t.to(device=device,dtype=torch.float32) for t in driver['states']]
            if int(driver.get('seed',-1))!=int(ctl.get('seed',-2)):
                raise ValueError('G53 donor/experimental seed mismatch')
            if len(donor_states)!=len(base_states):
                raise ValueError('G53 donor/baseline step count mismatch')
            for aa,bb in zip(donor_states,base_states):
                if aa.shape!=bb.shape: raise ValueError('G53 donor/baseline shape mismatch')
            if driver.get('initial_hash')!=initial_hash:
                raise ValueError('G53 donor/experimental step-0 noise hash mismatch')
            rec.update({'driver':ctl['driver'],'driver_request_id':driver.get('request_id'),'driver_arm':driver.get('arm'),'driver_seed':driver.get('seed'),'initial_matches_baseline':True,'initial_matches_driver':True})
        if mode=='record':
            rec.update({'trace':ctl['trace'],'target_rows':None,'row_width':None})
        # state shared by request-local hooks
        S={'input_video':None,'input_audio':None,'states':[],'audios':[],'vel_norms':[],'ok':False,'driver_pos_selected_norm':0.0,'driver_nonzero_selected_steps':0}
        def hook_forward(model, fk, step):
            # Do not index the packed x buffer with img_target_seq_idx: those are absolute
            # sequence positions, not row indices into a target-only tensor (caused 795GiB OOM).
            # Both requests use the same seed and identical rebound inputs, so native initial noise matches.
            va=prior_forward(model,fk,step) if prior_forward is not None else model(**fk)
            try:
                if mode=='record' and isinstance(va,(tuple,list)) and len(va)>=1 and torch.is_tensor(va[0]):
                    v=va[0].float(); norms=v.norm(dim=-1)
                    S['vel_norms'].append({'step':int(step),'median':float(norms.median()),'max':float(norms.max()),'shape':list(v.shape)})
            except Exception as e:
                _append(log,{'utc':_now(),'mode':mode,'stage':'vel_stat_error','error':repr(e)})
            return va
        def hook_on_step(step, video_rows, audio_rows):
            try:
                tgt=video_rows[target_slice]
                t_audio=audio_rows[audio_target_slice]
                if mode=='record':
                    if S['input_video'] is None:
                        pass
                    S['states'].append(tgt.detach().to('cpu',dtype=torch.float32).clone())
                    S['audios'].append(t_audio.detach().to('cpu',dtype=torch.float32).clone())
                    if rec.get('target_rows') is None:
                        rec['target_rows']=int(tgt.shape[0]); rec['row_width']=int(tgt.shape[1])
                else:
                    base=base_states[int(step)]; ba=base_audios[int(step)]
                    if base.shape!=tgt.shape: raise ValueError(f'G53 target shape {tuple(tgt.shape)} != {tuple(base.shape)}')
                    raw=tgt.detach().clone()
                    diff=raw-base
                    rn=diff.norm(dim=-1)
                    ev={'utc':_now(),'pid':os.getpid(),'version':VERSION,'mode':'apply','step':int(step),'seed':ctl.get('seed'),'arm':ctl.get('arm'),'gain':float(ctl.get('gain',1.0)),
                        'raw_delta_l2':float(diff.norm()),'raw_delta_maxabs':float(diff.abs().max()),'raw_changed_rows_gt_1e-6':int((rn>1e-6).sum()),'raw_selected_rows_gt_1e-6':int(((rn>1e-6)&(weights>1e-8)).sum()),
                        'selected_rows':int((weights>1e-8).sum())}
                    dv=donor_states[int(step)]-base
                    dn=dv.norm(dim=-1)
                    sel=weights>1e-8
                    sel_sum=float(dn[sel].sum()) if bool(sel.any()) else 0.0
                    ev.update({'driver_delta_l2':float(dv.norm()),'driver_delta_maxabs':float(dv.abs().max()),'driver_changed_rows_gt_1e-6':int((dn>1e-6).sum()),'driver_selected_rows_gt_1e-6':int(((dn>1e-6)&sel).sum()),'driver_selected_norm_sum':sel_sum})
                    if sel.any() and sel_sum>0.0:
                        S['driver_pos_selected_norm'] += sel_sum
                        S['driver_nonzero_selected_steps'] += int(bool(((dn>1e-6)&sel).any()))
                    new=base+(float(ctl.get('gain',1.0))*weights.unsqueeze(-1))*dv
                    tgt.copy_(new)
                    # lock entire audio and all unselected video tokens to baseline exactly
                    audio_rows.copy_(ba)
                    post=tgt-base
                    ev.update({'post_delta_l2':float(post.norm()),'post_delta_maxabs':float(post.abs().max()),'post_changed_rows_gt_1e-6':int((post.norm(dim=-1)>1e-6).sum()),'post_unselected_maxabs':float(post[weights<=1e-8].abs().max()) if bool((weights<=1e-8).any()) else 0.0,'audio_post_maxabs':float((audio_rows-ba).abs().max())})
                    _append(log,ev)
            except Exception as e:
                _append(log,{'utc':_now(),'pid':os.getpid(),'mode':mode,'stage':'on_step_error','step':int(step),'error':repr(e),'traceback':traceback.format_exc()})
                raise
            if prior_on_step is not None:
                return prior_on_step(step,video_rows,audio_rows)
        # record initial inputs from first forward hook needs forward callback to capture; integrated below
        if mode=='record':
            def rec_forward(model, fk, step):
                return prior_forward(model,fk,step) if prior_forward is not None else model(**fk)
            kwargs['model_forward']=rec_forward
        else:
            kwargs['model_forward']=hook_forward
        kwargs['on_step']=hook_on_step
        try:
            result=orig(*args,**kwargs)
            if mode=='record':
                rec.update({'ok':True,'steps':len(S['states']),'target_rows':int(S['states'][0].shape[0]),'row_width':int(S['states'][0].shape[1]),'vel_stats':S['vel_norms'],'utc_saved':_now()})
                tr={'version':VERSION,'request_id':ctl.get('request_id'),'seed':int(ctl.get('seed',-1)),'arm':ctl.get('arm'),'n_steps':len(S['states']),'states':S['states'],'audios':S['audios'],'initial_hash':initial_hash,'initial_video':None,'initial_audio':None,'meta':rec}
                p=Path(ctl['trace']); p.parent.mkdir(parents=True,exist_ok=True); tmp=p.with_suffix(p.suffix+'.tmp')
                torch.save(tr,str(tmp)); os.replace(tmp,p)
                rec['trace_bytes']=p.stat().st_size
            else:
                # record final post-lock delta at clean state
                if S['driver_nonzero_selected_steps']==0:
                    raise ValueError('G53 zero selected-row driver residual over all steps: refusing degenerate experiment')
                fin=result[0][target_slice].detach()-base_states[-1]
                rec.update({'ok':True,'driver_nonzero_selected_steps':int(S['driver_nonzero_selected_steps']),'driver_selected_norm_sum':float(S['driver_pos_selected_norm']),'final_delta_l2':float(fin.norm()),'final_delta_maxabs':float(fin.abs().max()),'final_changed_rows_gt_1e-6':int((fin.norm(dim=-1)>1e-6).sum())})
            _append(log,rec)
            return result
        except Exception as e:
            rec.update({'ok':False,'error':repr(e),'traceback':traceback.format_exc()}); _append(log,rec); raise
    wrapped.__name__='minimax_h3_denoise_loop_g53_steer'
    wrapped.__wrapped__=orig
    return wrapped
