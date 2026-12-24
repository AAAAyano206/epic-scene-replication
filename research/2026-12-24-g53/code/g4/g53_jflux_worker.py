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
import numpy as np
from pathlib import Path

VERSION = "g53-jflux-v2.2-multicover-packed-idx-lock-v4.2.0"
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
    # MiniMaxH3DenoiseBranch.x_buffer is [1, packed_seq, row_width]; some
    # callers wrap it in a one-element container.  Return the 2-D row view.
    if isinstance(x,(list,tuple)): x=x[0]
    if torch.is_tensor(x) and x.ndim==3 and int(x.shape[0])==1: x=x[0]
    return x

def _read_audio_x(fk, pos):
    ax=fk.get('audio_x')
    if ax is None: return None
    return ax[0] if isinstance(ax,(list,tuple)) else ax

def wrap_denoise_loop(orig):
    def wrapped(*args, **kwargs):
        ctl=_read_control()
        mode=(ctl or {}).get('mode','off')
        if mode not in ('record','apply','couple','jflux'):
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
        if mode=='jflux':
            if idx_v is None: raise ValueError('G53 JFLUX packed img_target_seq_idx absent')
            n_target=int(idx_v.numel())
            if n_target!=32256: raise ValueError(f'G53 JFLUX packed target index numel {n_target} != 32256')
            if idx_v.ndim!=1 or int(idx_v.min().cpu())<0 or int(idx_v.max().cpu())<0: raise ValueError('G53 JFLUX packed target idx malformed')
            if torch.unique(idx_v).numel()!=n_target: raise ValueError('G53 JFLUX packed target idx not unique')
            dt=np.load(ctl['direction'])['directions']
            if tuple(dt.shape)!=(n_target,96): raise ValueError(f'G53 JFLUX direction shape {dt.shape} != {(n_target,96)}')
            trace=torch.load(ctl['base_trace'],map_location='cpu',weights_only=False)
            if trace.get('request_id')!=ctl.get('base_trace_request_id'): raise ValueError(f"G53 JFLUX base trace request mismatch {trace.get('request_id')} vs {ctl.get('base_trace_request_id')}")
            if int(trace.get('seed',-1))!=int(ctl.get('seed',-2)): raise ValueError('G53 JFLUX base trace seed mismatch')
            if trace.get('arm')!='g1-base': raise ValueError(f"G53 JFLUX base trace arm {trace.get('arm')} != g1-base")
            if trace.get('initial_hash')!=initial_hash: raise ValueError('G53 JFLUX initial video noise hash mismatch against base trace')
            if len(trace.get('states',[]))!=14: raise ValueError(f"G53 JFLUX base trace steps {len(trace.get('states',[]))} != 14")
            base_states=[t.to(device=device,dtype=torch.float32) for t in trace['states']]
            base_audios=[t.to(device=device,dtype=torch.float32) for t in trace.get('audios',[])]
            if len(base_states)!=14 or len(base_audios)!=14: raise ValueError('G53 JFLUX base trace audio/state step count mismatch')
            for aa in base_states:
                if tuple(aa.shape)!=(n_target,96): raise ValueError(f'G53 JFLUX base trace state shape {tuple(aa.shape)} != {(n_target,96)}')
            rec.update({'base_trace':ctl['base_trace'],'base_trace_request_id':trace.get('request_id'),'base_trace_seed':trace.get('seed'),'base_trace_initial_hash':trace.get('initial_hash'),'packed_target_idx_numel':n_target,'packed_target_idx_min':int(idx_v.min().cpu()),'packed_target_idx_max':int(idx_v.max().cpu()),'packed_target_idx_unique':int(torch.unique(idx_v).numel()),'packed_target_idx_is_range':bool(torch.equal(idx_v.sort().values,torch.arange(n_target,device=idx_v.device))),'packed_target_idx_is_identity':bool(torch.equal(idx_v.to(torch.long),torch.arange(n_target,device=idx_v.device)))})
        if mode in ('apply','couple'):
            trace=torch.load(ctl['trace'],map_location='cpu',weights_only=False)
            base_states=[t.to(device=device,dtype=torch.float32) for t in trace['states']]
            base_audios=[t.to(device=device,dtype=torch.float32) for t in trace['audios']]
            mz=np.load(ctl['mask'])
            w=mz['weights'].astype('float32')
            if w.ndim!=1 or int(w.shape[0])!=int(base_states[0].shape[0]):
                raise ValueError(f'G53 mask length {w.shape} != baseline target rows {tuple(base_states[0].shape)}')
            weights=torch.from_numpy(w).to(device=device,dtype=torch.float32)
            rec['causal_coupling']=bool(mode=='couple')
            rec.update({'trace':ctl['trace'],'trace_request_id':trace.get('request_id'),'trace_seed':trace.get('seed'),'mask':ctl['mask'],'mask_sha256':ctl.get('mask_sha256'),'gain':float(ctl.get('gain',1.0)),'n_steps_trace':len(base_states),'target_rows':int(base_states[0].shape[0]),'row_width':int(base_states[0].shape[1]),'selected_rows':int((w>1e-8).sum()),'selected_rows_full':int((w>=0.999).sum()),'weight_sum':float(w.sum())})
            if mode=='couple' and ctl.get('encoder_response'):
                import hashlib as _hl
                er=np.load(ctl['encoder_response']); ep=er['pred_mm'].astype('float64')
                if ep.shape!=(480,4) or not np.isfinite(ep).all():
                    raise ValueError(f'G53 encoder response invalid {ep.shape}')
                sizes=[1,4,4,4,4]; tok_w=np.zeros(32,dtype='float32'); tok_lo=[]; tok_hi=[]
                for ti in range(32):
                    a=(ti//5)*17+sum(sizes[:ti%5]); b=a+sizes[ti%5]-1; lo=5*a; hi=min(480,5*b+5); tok_lo.append(lo); tok_hi.append(hi)
                    tok_w[ti]=float(np.clip(max(0.0,float(ep[lo:hi].max()))/float(ctl.get('encoder_norm_mm',56.18137741088867)),0.0,1.0)) if (hi>lo and lo<480) else 0.0
                rowtok=torch.arange(weights.numel(),device=device)//1008
                rowgate=torch.from_numpy(tok_w).to(device=device)[rowtok]
                weights=weights*rowgate
                rec.update({'encoder_response':ctl['encoder_response'],'encoder_model_sha256':_hl.sha256(Path(ctl['encoder_model']).read_bytes()).hexdigest() if ctl.get('encoder_model') else None,'encoder_response_sha256':_hl.sha256(Path(ctl['encoder_response']).read_bytes()).hexdigest(),'encoder_norm_mm':float(ctl.get('encoder_norm_mm',56.18137741088867)),'encoder_pred_peak_mm':float(ep.max()),'encoder_token_weights':tok_w.tolist(),'encoder_effective_rows':int((weights>1e-8).sum()),'encoder_weight_sum':float(weights.sum()),'mask_binary_nonzero_before_encoder':int((w>0).sum()),'mask_nonzero':int((weights>0).sum())})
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
        NP_DIR=None
        if mode=='jflux':
            dz=np.load(ctl['direction']); dd=dz['directions']; rr=np.flatnonzero(np.linalg.norm(dd,axis=1)>1e-9).astype('int64')
            sel_np=np.zeros(int(dd.shape[0]),dtype=bool); sel_np[rr]=True
            NP_DIR=type('Dir',(),{'directions':dd.astype('float32'),'rows':rr,'sel_mask':sel_np})()
            rec.update({'jflux_direction':ctl['direction'],'jflux_sha256':hashlib.sha256(Path(ctl['direction']).read_bytes()).hexdigest(),'jflux_rows':int(rr.size),'jflux_gain':float(ctl.get('gain',1.0)),'jflux_direction_l2':float(np.linalg.norm(dd.astype('float32')))})
        S={'input_video':None,'input_audio':None,'states':[],'audios':[],'vel_norms':[],'ok':False,'driver_pos_selected_norm':0.0,'driver_nonzero_selected_steps':0,'force_nonzero_steps':0,'force_l2_sum':0.0,'jflux_native_sel_l2_sum':0.0,'jflux_post_sel_l2_last':0.0,'jflux_post_unselected_maxabs':0.0,'native_delta_l2_last':0.0,'native_sel_delta_l2_last':0.0}
        def hook_forward(model, fk, step):
            # Record only calls the untouched original forward.  apply uses hybrid
            # clean-latent substitution in on_step (v2 behaviour, kept for G1).
            # couple (v3.0.0) additionally injects the previous-step physical residual
            # into the *packed model input buffer* before the OWN forward.  After the
            # forward the unforced trajectory continues; no hidden output is clamped.
            f_ev={'utc':_now(),'pid':os.getpid(),'version':VERSION,'mode':mode,'stage':'forward_force','step':int(step),'seed':ctl.get('seed'),'arm':ctl.get('arm')}
            try:
                if mode=='jflux':
                    if k_dummy := False: pass
                    dvec=torch.from_numpy(NP_DIR.directions).to(device=device,dtype=torch.float32)
                    rows=torch.from_numpy(NP_DIR.rows).to(device=device,dtype=torch.long)
                    force=float(ctl.get('gain',1.0))*dvec[rows]
                    fn=force.norm(dim=-1)
                    xv=_read_video_x(fk,torch)
                    if xv.ndim!=2: raise ValueError(f'G53 JFLUX packed x must be 2D got {tuple(xv.shape)}')
                    width=int(xv.shape[1]); height=int(xv.shape[0])
                    if rows.numel()!=int(NP_DIR.rows.shape[0]) or rows.numel()<=0: raise ValueError('G53 JFLUX zero rows')
                    if int(rows.min())<0 or int(rows.max())>=height: raise ValueError('G53 JFLUX row index out of packed buffer')
                    if width!=int(dvec.shape[1]): raise ValueError(f'G53 JFLUX hidden width {width} != direction width {dvec.shape[1]}')
                    ix=idx_v.to(device=xv.device,dtype=torch.long).index_select(0,rows)
                    if ix.numel()!=rows.numel() or torch.unique(ix).numel()!=rows.numel(): raise ValueError('G53 JFLUX mapped packed ix not unique')
                    if int(ix.min())<0 or int(ix.max())>=height: raise ValueError('G53 JFLUX mapped packed ix out of buffer range')
                    cur=xv.index_select(0,ix)
                    forced=(cur+force.to(device=xv.device,dtype=xv.dtype))
                    xv.index_copy_(0,ix,forced)
                    real=(forced-cur).float()
                    f_ev.update({'packed_seq_len':height,'local_rows_min':int(rows.min()),'local_rows_max':int(rows.max()),'packed_ix_min':int(ix.min()),'packed_ix_max':int(ix.max()),'packed_ix_is_identity':bool(torch.equal(ix,torch.arange(height,device=ix.device)[rows])) if int(ix.max())==int(rows.max()) else False,'force_l2':float(force.norm()),'force_maxabs':float(force.abs().max()),'forced_rows_gt_1e-6':int((fn>1e-6).sum()),'selected_rows':int(rows.numel()),'applied':True,'actual_input_change_l2':float(real.norm()),'pre_step_native_l2':float(cur.float().norm()),'direction_sha256':ctl.get('direction_sha256'),'direction_rows':int(rows.numel())})
                    if float(force.norm())>0: S['force_l2_sum']+=float(force.norm()); S['force_nonzero_steps']+=1
                    _append(log,f_ev)
                elif mode=='couple':
                    k=int(step)
                    if k<=0:
                        f_ev.update({'force_l2':0.0,'force_maxabs':0.0,'forced_rows_gt_1e-6':0,'selected_rows':int((weights>1e-8).sum()),'applied':False,'reason':'step0_no_previous_driver_state'})
                    elif base_states is None or k-1>=len(base_states):
                        raise ValueError(f'G53 couple step {k} no previous driver state')
                    else:
                        dv=donor_states[k-1]-base_states[k-1]
                        direction=dv.to(device=device,dtype=torch.float32)
                        force=(float(ctl.get('gain',1.0))*weights.unsqueeze(-1))*direction
                        fn=force.norm(dim=-1)
                        xv=_read_video_x(fk,torch)
                        if idx_v is None or xv.shape[0]!=positive.img_pos.shape[0]:
                            raise ValueError(f'G53 packed x shape {tuple(xv.shape)} incompatible with layout {int(positive.img_pos.shape[0])}')
                        ix=idx_v.to(device=xv.device,dtype=torch.long)
                        if xv.shape[1]!=force.shape[1]: raise ValueError(f'G53 hidden width {xv.shape[1]} != driver width {force.shape[1]}')
                        cur=xv.index_select(0,ix)
                        forced=(cur+force.to(device=xv.device,dtype=xv.dtype))
                        xv.index_copy_(0,ix,forced)
                        real=(forced-cur).float()
                        f_ev.update({'force_l2':float(force.norm()),'force_maxabs':float(force.abs().max()),'forced_rows_gt_1e-6':int((fn>1e-6).sum()),'selected_rows':int((weights>1e-8).sum()),'applied':True,'actual_input_change_l2':float(real.norm()),'pre_step_native_l2':float(cur.float().norm())})
                        if float(force.norm())>0: S['force_l2_sum']+=float(force.norm()); S['force_nonzero_steps']+=1
                    _append(log,f_ev)
                va=prior_forward(model,fk,step) if prior_forward is not None else model(**fk)
                if mode=='record' and isinstance(va,(tuple,list)) and len(va)>=1 and torch.is_tensor(va[0]):
                    v=va[0].float(); norms=v.norm(dim=-1)
                    S['vel_norms'].append({'step':int(step),'median':float(norms.median()),'max':float(norms.max()),'shape':list(v.shape)})
            except Exception as e:
                _append(log,{'utc':_now(),'pid':os.getpid(),'mode':mode,'stage':'forward_force_error','step':int(step),'error':repr(e),'traceback':traceback.format_exc()})
                raise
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
                elif mode=='jflux':
                    base=base_states[int(step)]; ba=base_audios[int(step)]
                    if base.shape!=tgt.shape: raise ValueError(f'G53 JFLUX target shape {tuple(tgt.shape)} != {tuple(base.shape)}')
                    sel=torch.from_numpy(NP_DIR.sel_mask).to(device=tgt.device)
                    raw=tgt.detach().clone(); diff=raw-base; rn=diff.norm(dim=-1)
                    ev={'utc':_now(),'pid':os.getpid(),'version':VERSION,'mode':mode,'stage':'on_step_lock','step':int(step),'seed':ctl.get('seed'),'arm':ctl.get('arm'),'gain':float(ctl.get('gain',1.0)),'target_rows':int(tgt.shape[0]),'selected_rows':int(sel.sum()),'raw_native_l2':float(diff.norm()),'raw_changed_rows_gt_1e-6':int((rn>1e-6).sum()),'raw_selected_l2':float(diff[sel].norm()),'raw_unselected_l2':float(diff[~sel].norm())}
                    tgt[~sel]=base[~sel]
                    if audio_rows.shape==ba.shape: audio_rows.copy_(ba)
                    else: audio_rows[audio_target_slice].copy_(ba)
                    post=tgt-base; post_n=post[sel].norm(); un_max=float(post[~sel].abs().max()) if bool((~sel).any()) else 0.0
                    S['jflux_native_sel_l2_sum']+=float(diff[sel].norm()); S['jflux_post_sel_l2_last']=float(post_n); S['jflux_post_unselected_maxabs']=max(S['jflux_post_unselected_maxabs'],un_max)
                    ev.update({'post_selected_l2':float(post_n),'post_unselected_maxabs':un_max,'post_unselected_changed_gt1e-6':int((post[~sel].norm(dim=-1)>1e-6).sum()),'audio_locked_exact':bool(torch.equal(t_audio,ba) if t_audio.shape==ba.shape else False),'native_preserved':bool(torch.equal(tgt[sel],raw[sel]))})
                    _append(log,ev)
                elif mode in ('apply','couple'):
                    base=base_states[int(step)]; ba=base_audios[int(step)]
                    if base.shape!=tgt.shape: raise ValueError(f'G53 target shape {tuple(tgt.shape)} != {tuple(base.shape)}')
                    raw=tgt.detach().clone()
                    diff=raw-base
                    rn=diff.norm(dim=-1)
                    ev={'utc':_now(),'pid':os.getpid(),'version':VERSION,'mode':mode,'step':int(step),'seed':ctl.get('seed'),'arm':ctl.get('arm'),'gain':float(ctl.get('gain',1.0)),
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
                    sel=weights>1e-8
                    if mode=='apply':
                        new=base+(float(ctl.get('gain',1.0))*weights.unsqueeze(-1))*dv
                        tgt.copy_(new)
                        # G1 historical part-causal hybrid substitution (reported as such).
                        audio_rows.copy_(ba)
                        post=tgt-base
                        ev.update({'post_delta_l2':float(post.norm()),'post_delta_maxabs':float(post.abs().max()),'post_changed_rows_gt_1e-6':int((post.norm(dim=-1)>1e-6).sum()),'post_unselected_maxabs':float(post[~sel].abs().max()) if bool((~sel).any()) else 0.0,'preserved_native_selected_delta_l2':0.0})
                    else:
                        # G2: preserve the model's OWN post-update propagation on all
                        # selected rows; only lock event-prefix/unselected/audio to base.
                        if bool(sel.any()):
                            tgt[~sel]=base[~sel]
                        audio_rows.copy_(ba)
                        post=tgt-base
                        pn=post[sel].norm(dim=-1) if bool(sel.any()) else torch.zeros(0,device=post.device)
                        S['native_delta_l2_last']=float(post.norm()); S['native_sel_delta_l2_last']=float(post[sel].norm()) if bool(sel.any()) else 0.0
                        ev.update({'post_delta_l2':float(post.norm()),'post_delta_maxabs':float(post.abs().max()),'post_changed_rows_gt_1e-6':int((post.norm(dim=-1)>1e-6).sum()),'post_unselected_maxabs':float(post[~sel].abs().max()) if bool((~sel).any()) else 0.0,'preserved_native_selected_delta_l2':S['native_sel_delta_l2_last'],'native_selected_rows_gt_1e-6':int((pn>1e-6).sum()) if bool(sel.any()) else 0})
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
            elif mode=='jflux':
                if S['force_nonzero_steps']<=0 or S['force_l2_sum']<=0.0: raise ValueError('G53 JFLUX degenerate zero force')
                if S['jflux_native_sel_l2_sum']<=0.0 or S['jflux_post_sel_l2_last']<=0.0: raise ValueError('G53 JFLUX degenerate: selected rows had no native update')
                if S['jflux_post_unselected_maxabs']>0.0: raise ValueError('G53 JFLUX nonselected rows not locked exactly')
                rec.update({'ok':True,'jflux_force_nonzero_steps':int(S['force_nonzero_steps']),'jflux_force_l2_sum':float(S['force_l2_sum']),'jflux_direction_rows':int(NP_DIR.rows.size),'jflux_native_sel_l2_sum':float(S['jflux_native_sel_l2_sum']),'jflux_post_sel_l2_last':float(S['jflux_post_sel_l2_last']),'jflux_post_unselected_maxabs':float(S['jflux_post_unselected_maxabs'])})
                _append(log,rec); return result
            else:
                # record final post-lock delta at clean state
                if S['driver_nonzero_selected_steps']==0:
                    raise ValueError('G53 zero selected-row driver residual over all steps: refusing degenerate experiment')
                if mode=='couple' and (S['force_nonzero_steps']<=0 or S['force_l2_sum']<=0.0 or S['native_sel_delta_l2_last']<=0.0):
                    raise ValueError(f"G53 degenerate coupled experiment: force_nonzero_steps={S['force_nonzero_steps']} force_l2_sum={S['force_l2_sum']} native_selected_delta_last={S['native_sel_delta_l2_last']}")
                fin=result[0][target_slice].detach()-base_states[-1]
                rec.update({'ok':True,'driver_nonzero_selected_steps':int(S['driver_nonzero_selected_steps']),'driver_selected_norm_sum':float(S['driver_pos_selected_norm']),'force_nonzero_steps':int(S['force_nonzero_steps']),'force_l2_sum':float(S['force_l2_sum']),'native_delta_l2_last':float(S['native_delta_l2_last']),'native_selected_delta_last':float(S['native_sel_delta_l2_last']),'final_delta_l2':float(fin.norm()),'final_delta_maxabs':float(fin.abs().max()),'final_changed_rows_gt_1e-6':int((fin.norm(dim=-1)>1e-6).sum())})
            _append(log,rec)
            return result
        except Exception as e:
            rec.update({'ok':False,'error':repr(e),'traceback':traceback.format_exc()}); _append(log,rec); raise
    wrapped.__name__='minimax_h3_denoise_loop_g53_steer'
    wrapped.__wrapped__=orig
    return wrapped
