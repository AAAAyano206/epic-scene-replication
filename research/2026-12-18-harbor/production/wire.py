"""Six helical steel strands around the existing 21-node lead for close tracking."""
import numpy as np
def install(load):
    cls=load.Leads
    previous=cls.__init__
    prior=cls.update
    def init(self,*args):
        previous(self,*args)
        light=load.steel('Clean wire',(.291,.253,.191),.285,.79)
        dark=load.steel('Oil wire',(.122,.112,.092),.42,.81)
        self.braid=[]
        for sp,ends in self.ob:
            sp.data.bevel_depth=.018
            self.braid.append([load.tube('Wire lay',[(0.,0.,0.)]*961,.0109,light if j%2 else dark,self.carrier,False,1) for j in range(6)])
    def follow(self,rows,force):
        prior(self,rows,force)
        for (sp,ends),ropes in zip(self.ob,self.braid):
            buf=np.zeros(84,dtype='f')
            sp.data.splines[0].points.foreach_get('co',buf)
            curve=buf.reshape(-1,4)[:,:3].astype('d')
            x=np.r_[0,np.cumsum(np.linalg.norm(np.diff(curve,axis=0),axis=1))]
            u=np.linspace(0,x[-1],961)
            c=np.stack([np.interp(u,x,col) for col in curve.T],axis=1)
            def norm(v):return v/np.maximum(.00001,np.linalg.norm(v,axis=1)[:,None])
            t=norm(np.gradient(c,axis=0));b=norm(np.cross(t,[0,0,1]))
            normal=np.cross(b,t)
            for j,rope in enumerate(ropes):
                r=(u/.337+j/6)*2*np.pi
                v=c+.022*(b*np.cos(r)[:,None]+normal*np.sin(r)[:,None])
                rope.data.splines[0].points.foreach_set('co',np.c_[v,np.ones(len(u))].astype('f').ravel())
                rope.data.update_tag()
    cls.__init__=init;cls.update=follow
