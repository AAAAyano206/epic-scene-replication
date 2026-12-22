"""Offline verification, including which weights the existing token graph can actually use."""
from learn import *
import unittest
class Learning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model=np.load(HERE/'programs/learned.npz')
        cls.X=inputs()[2]
        cls.labels=np.load(HERE/'programs/risk-labels.npz')['labels']
        cls.pred,cls.fitparams,cls.check=fit(cls.X,cls.labels)
    def test_model_integrity(self):
        d=self.model
        self.assertEqual(d['strength'].shape,(96,4))
        self.assertTrue(np.isfinite(d['strength']).all())
        self.assertTrue(np.all((d['strength']>=0)&(d['strength']<=1)))
        np.testing.assert_allclose(self.pred,d['risk'],atol=1e-6)
        np.testing.assert_allclose(gate(self.pred,d['history'],d['load'],static_prior()['prior_discount']),d['strength'],atol=1e-6)
        self.assertEqual(sha(HERE/'programs/learned.npz'),read(HERE/'programs/training.json')['model_sha'])
    def test_holdout_not_used(self):
        y=self.labels.copy()
        y[:2,37:48]=1-y[:2,37:48]
        y[2]=1-y[2]
        pred,coeff,_=fit(self.X,y)
        np.testing.assert_array_equal(pred,self.pred)
        for k in coeff:np.testing.assert_array_equal(coeff[k],self.fitparams[k])
    def test_history(self):
        h=self.model['history']
        self.assertTrue((np.diff(h,axis=0)>=0).all())
        self.assertTrue(self.model['load'][55:].max()>0)
        np.testing.assert_equal(np.ptp(h[47:],axis=0),np.zeros(4))
        self.assertTrue(np.ptp(h[38:48,2])>0.1)
        self.assertTrue(np.ptp(h[38:48,3])==0)
    def test_local_release(self):
        s=np.tile(.5,(96,4));h=np.zeros_like(s);load=np.ones(96)
        a=gate(s,h,load,0.)
        for j in (1,2,3):
            upd=h.copy();upd[39:,j]=.044
            b=gate(s,upd,load,0.)
            self.assertEqual(np.argwhere(a!=b).tolist(),[[39,j]])
            self.assertLess(b[39,j],a[39,j])
        c=gate(s,h,load,static_prior()['prior_discount'])
        np.testing.assert_array_equal(a[:,[0,1,3]],c[:,[0,1,3]])
    def test_attention_wiring(self):
        with np.load(F/'g8/programs/anchor.attn.npz') as a, np.load(HERE/'programs/learned.attn.npz') as b:
            for k in ('rows','part','stamp','weight','src','back'):
                np.testing.assert_array_equal(a[k],b[k])
            np.testing.assert_array_equal(b['strength'],self.model['strength'][b['stamp'],b['part']])
            self.assertTrue(np.any(a['strength']!=b['strength']))
    def test_sources(self):
        for source in read(HERE/'programs/training-inputs.json'):
            k=source['name'];settings=read(R/f'evidence/{k}-settings.json')
            evidence=read(R/f'evidence/{k}-probe.json')
            self.assertEqual(source['seed'],settings['seed'])
            self.assertEqual(source['flow'],evidence['flow_sha256'])
            self.assertEqual(source['video'],evidence['sha256'])
def audit():
    path=F/'g8/programs/anchor.attn.npz';d=np.load(path,allow_pickle=False)
    data=np.load(HERE/'programs/learned.npz',allow_pickle=False)
    applied=data['strength'][d['stamp'],d['part']]
    nodisc=gate(data['risk'],data['history'],data['load'],0)[d['stamp'],d['part']]
    results={}
    for i,k in enumerate(PARTS):
        p=d['part']==i
        t=d['stamp'][p]
        results[k]=dict(rows=int(p.sum()),mean=float(applied[p].mean()),
            interval_rows=int(((t>=38)&(t<=47)).sum()),stamps=np.unique(t).tolist())
    uv,vis,*_=inputs()
    edge=np.load(F/'geometry/target.npz')['edge']
    edge_score=np.load(F/'geometry/occlusion.npz')['edge_score']
    details=[]
    for i in range(38,48):
        points=np.floor((uv[i]+[0,72])/32).astype(int)
        seen=[]
        for e,(a,b) in enumerate(edge):
            if 8<=a<22 and 8<=b<22 and min(vis[i,a],vis[i,b],edge_score[i,e])>.25 and not np.array_equal(points[a],points[b]):
                seen.append((int(a),int(b)))
        details.append(dict(frame=i,visible_geometry_edges=seen,scheduled_in_h3=bool(i in d['stamp'])))
    out=dict(graph_sha=sha(path),learning_sha=sha(HERE/'programs/learned.npz'),
             overall_mean=float(applied.mean()),max_static_change_on_graph=float(np.abs(nodisc-applied).max()),
             parts=results,geometry=details)
    write(HERE/'programs/coverage.json',out)
    print('selected counts',[(q['rows'],q['interval_rows']) for q in results.values()])
    print('potential roof edges',[(r['frame'],len(r['visible_geometry_edges'])) for r in details])
    print('discount on graph',out['max_static_change_on_graph'])
if __name__=='__main__':
    audit()
    unittest.main()
