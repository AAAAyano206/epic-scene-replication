"""Keep the training schedule and data split fixed. Replace the feature map only."""
import numpy as np
import brdf
def radial(wi,wo):
    a,b=[np.asarray(x,dtype='d')for x in (wi,wo)]
    c,d=[x[:,2].clip(0,1)for x in (a,b)]
    h=a+b
    theta=np.arctan2(np.linalg.norm(h[:,:2],axis=1),np.maximum(h[:,2],1e-9))
    halfcos=((a*b).sum(1)*.5+.5).clip(0.,1.)**.5
    f=[np.minimum(c,d),np.maximum(c,d),halfcos,(1-halfcos)**5,
       theta,np.log(theta+.0003),np.log(.0008+c*d)]
    for width in (.001,.004,.02,.1,.4):
        f.append(1/(1+(theta/width)**2))
    return np.column_stack(f).astype('f')
def install():
    brdf.reciprocal_features=radial
    brdf.FEATURE_NAMES=('min_cos','max_cos','cos_d','fresnel','theta_h','ln_h','ln_product','lobe1','lobe4','lobe20','lobe100','lobe400')
    brdf.N_FEATURES=len(brdf.FEATURE_NAMES)
if __name__=='__main__':
    install()
    brdf.main()
