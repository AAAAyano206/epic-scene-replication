"""Separate structural node displacement from global rotation/translation, in asset metres."""
from pathlib import Path
import numpy as np
from functools import lru_cache
base=Path(__file__).resolve().parents[1]
@lru_cache(maxsize=2)
def read(case='rollover'):
 with np.load(base/'solver/outputs'/(case+'.npz')) as d:
  v=d['structure_nodes_rest'].astype(float)
  p=d['structure_nodes_xyz'].astype(float)
  force=d['structure_contact_force']
  active=d['structure_member_active']
  strain=d['structure_member_plastic_strain']
  labels=d['node_label']
 a=v-v.mean(0);b=p-p.mean(1)[:,None,:]
 u,s,vt=np.linalg.svd(a.T@b)
 u[:,:,-1]*=np.linalg.det(u@vt)[:,None];r=u@vt
 center=p.mean(1)-v.mean(0)@r
 delta=(p-center[:,None,:]) @ r.transpose(0,2,1)-v
 assert abs(np.linalg.det(r)-1).max()<1e-6
 assert np.abs((v+delta)@r+center[:,None,:]-p).max()<1e-5
 return dict(v=v,p=p,r=r,center=center,delta=delta,force=force,active=active,strain=strain,labels=labels)
def bind(points,nodes,k=8):
 from scipy.spatial import cKDTree
 dist,idx=cKDTree(nodes).query(points,k=k)
 weight=np.maximum(dist,.01)**-3
 return idx, (weight/weight.sum(1,keepdims=True)).astype('f')
def sample(field,weights):
 i,w=weights
 return (field.astype('f')[i]*w[:,:,None]).sum(axis=1)
