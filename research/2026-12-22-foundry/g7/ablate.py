"""Recompile with one feedback source changed. No extra sampling. Do not infer film quality."""
from relations import *
def verify():
    root=D/'g7/programs'
    diag=read(D/'g6/evidence/memory-diagnosis.json')
    prior=read(D/'g6/evidence/baseline-diagnosis.json')
    src=read(root/'search.json')
    inputs=tracks();p,_,_,f,*_=inputs
    g=measure(root/'guide-flow.npz',p,f)
    a=measure(root/'memory-flow.npz',p,f)
    original=(root/'adapt.py').read_text()
    old=np.load(root/'adapt.state.npz')
    def test(d,m,lit):
        arrays=construct(d,m,g,inputs)
        code,_,sources=generate(d,prior,lit,arrays)
        return dict(same_program=code==original,same_tensors=all(np.array_equal(old[k],v) for k,v in arrays.items()),
                    max_weight_change=float(np.abs(arrays['risk']-old['risk']).max()),uses_source_loss='(actual-source)' in code,
                    expression_sha=hashlib.sha256(code.encode()).hexdigest(),papers=sources)
    result={'exact':test(diag,a,src),'diagnosis_swap':test(prior,a,src),
            'flow_swap':test(diag,g,src),'without_self_similarity':test(diag,a,dict(ranked=[]))}
    write(D/'g7/evidence/ablation.json',result)
    assert result['exact']['same_program'] and result['exact']['same_tensors']
    print({k:(v['same_program'],v['same_tensors']) for k,v in result.items()})
if __name__=='__main__':verify()
