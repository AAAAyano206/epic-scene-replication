// Reduced search world for intercept positions. No prescribed vehicle poses.
// The selected parameters must also survive the complete 13-body production run.
#include <mujoco/mujoco.h>
#include <cmath>
#include <algorithm>
#include <array>
#include <cstring>
using namespace std;
using V=array<double,3>;
V plusv(V a,V b){for(int i=0;i<3;i++)a[i]+=b[i];return a;}
V operator+(V a,V b){return plusv(a,b);}
V operator-(V a,V b){for(int i=0;i<3;i++)a[i]-=b[i];return a;}
V operator*(V a,double v){for(auto&i:a)i*=v;return a;}
double dot(V a,V b){return mju_dot3(a.data(),b.data());}
double norm(V a){return sqrt(dot(a,a));}
V xyz(const double*p){return {p[0],p[1],p[2]};}
V flat(V a){a[2]=0;return a*(1./max(.00001,norm(a)));}
const double dt=1./240;
struct B {
    int i; mjModel*m; mjData*d; V x,y,z,p,o,v,w;
    B(mjModel*M,mjData*D,int I):i(I),m(M),d(D){
        auto a=d->xmat+9*i;x={a[0],a[3],a[6]};y={a[1],a[4],a[7]};z={a[2],a[5],a[8]};
        p=xyz(d->xpos+3*i);o=xyz(d->xipos+3*i);
        double vv[6]; mj_objectVelocity(m,d,mjOBJ_BODY,i,vv,0);v=xyz(vv+3);w=xyz(vv);
    }
    V vel(V u){V r=u-o,b;mju_cross(b.data(),w.data(),r.data());return v+b;}
    void force(V f,V q){mj_applyFT(m,d,f.data(),nullptr,q.data(),i,d->qfrc_applied);}
    void torque(double yaw){V t={0,0,yaw};mj_applyFT(m,d,nullptr,t.data(),o.data(),i,d->qfrc_applied);}
};
void drive(B&b,double heading,double wanted,double&steer,double damage,bool police){
    const double mass=police?1900:2860,track=police?.8:.86,wb=police?1.46:1.59;
    double fSpeed=dot(b.v,b.y);
    double yaw=atan2(-b.y[0],b.y[1]);
    double err=remainder(heading-yaw,2*M_PI);
    double lim=police?.34:.16;
    steer+=clamp(clamp(.92*err-b.w[2]*.75,-lim,lim)-steer,-dt*.85,dt*.85);
    double total=0;V pt[4],f[4]; double weight[4];int n=0;
    if(abs(b.z[2])>.54)for(double ax:{-wb,wb})for(double sx:{-track,track}){
        V p=b.p+b.x*sx+b.y*ax+b.z*.55,v=b.vel(p);
        double comp=.62-p[2];if(comp<=0)continue;
        double N=clamp(98000.*comp-11200.*v[2],0.,34000.);
        total+=N;
        V front=b.y,right=b.x;
        if(ax>0){front=b.y*cos(steer)-b.x*sin(steer);right=b.x*cos(steer)+b.y*sin(steer);}
        double grip=police?max(.28,1.-damage*1.15):1.;
        double lat=clamp(-dot(v,right)*9200.*grip,-N*.86*grip,N*.86*grip);
        b.force(flat(right)*lat+V{0,0,N},p);
        f[n]=flat(front);weight[n]=N;pt[n++]=p;
    }
    double thrust=clamp((wanted-fSpeed)*mass*(wanted>1?2.25:2.),-total*1.05,total*1.48);
    for(int k=0;k<n;k++)b.force(f[k]*(thrust*weight[k]/max(1.,total)),pt[k]);
    b.force(b.v*(-85.-1.45*norm(b.v)-(police&&damage>.18?mass*.9:0)),b.o);
    b.torque(clamp(err*(police?12000.:82000.)-b.w[2]*(police?8500.:31000.),-43500.,43500.));
}
void shoe(B&b){
    for(double sx:{-1.32,1.32})for(double sy:{-1.28,1.28}){
        V p=b.p+b.x*sx+b.y*sy-b.z*1.4,v=b.vel(p);if(p[2]>.04)continue;
        double N=clamp(5e5*(.04-p[2])-36000*v[2],0.,52000.);
        v[2]=0;double speed=norm(v);
        b.force((speed>.01?v*(-min(.12*N,2800.)/speed):V{})+V{0,0,N},p);
    }
    V v=b.v;v[2]=0;b.force(v*(-min(7600*9.81*.08/max(.01,norm(v)),2200.)),b.o);b.torque(-26000*b.w[2]);
}
extern "C" void trial(mjModel*m,mjData*d,const double*controls,const double*args,int steps,double*result,double*trace){
    double steer[]={args[0],args[1],0,0},damage[4]={};
    double rest=args[2];mj_forward(m,d);
    double hits[2]={-1,-1},imp[2]={},roll[2]={},height[2]={},touch=0,overlap=0,lead=0,twist=0;
    for(int t=0;t<steps;t++){
        mju_zero(d->qfrc_applied,m->nv);
        B cars[]={B(m,d,1),B(m,d,2),B(m,d,4),B(m,d,5)},b(m,d,3);
        const double*u=controls+4*t;
        for(int i=0;i<2;i++){
            auto&c=cars[i];drive(c,u[2*i],u[2*i+1],steer[i],0,false);
            V p=c.p-c.y*2.64+c.z*.54,q=b.p+b.x*(i==0?-1.22:1.22)+b.y*1.53-b.z*.85;
            double length=norm(p-q);lead=max(lead,length);V axis=(p-q)*(1/max(.00001,length));
            if(length>rest){
                V z=axis*clamp(85000.*(length-rest)+8500.*dot(c.vel(p)-b.vel(q),axis),0.,125000.);
                b.force(z,q);c.force(z*(-1),p);
            }
            for(int j=2;j<4;j++){
                auto&cop=cars[j];
                for(int k=1;k<12;k++){V delta=p+(q-p)*(k/12.)-cop.p;
                   if(abs(dot(delta,cop.x))<1.02&&abs(dot(delta,cop.y))<2.49&&abs(dot(delta,cop.z)-.8)<.77)overlap+=dt;}
            }
        }
        shoe(b);
        for(int j=0;j<2;j++){
            auto&c=cars[2+j];int a=3+j*2;
            drive(c,damage[j+2]>.2?0:args[a],damage[j+2]>.2?0:args[a+1],steer[j+2],damage[j+2],true);
            double angle=acos(clamp(c.z[2],-1.,1.));
            roll[j]=max(roll[j],angle);height[j]=max(height[j],c.p[2]);
        }
        if(trace&&t%2==0){
            for(int j=0;j<5;j++){
                B&c=j==2?b:cars[j>2?j-1:j];double*out=trace+(t/2)*30+j*6;
                for(int k=0;k<3;k++)out[k]=c.p[k];out[3]=atan2(-c.y[0],c.y[1]);out[4]=atan2(-c.x[2],c.z[2]);out[5]=norm(c.v);
            }
        }
        mj_step(m,d);
        for(int l=0;l<d->ncon;l++){
            auto&con=d->contact[l];int i=m->geom_bodyid[con.geom1],j=m->geom_bodyid[con.geom2];
            if(i>j)swap(i,j);if(i==0||j<4)continue;
            double f[6];mj_contactForce(m,d,l,f);double a=abs(f[0])*dt;
            if(i<=2)touch+=a;
            if(i==3&&a>1){
                if(hits[j-4]<0)hits[j-4]=dt*t;
                imp[j-4]+=a;
            }
            damage[j-2]+=a/8000.;if(i>=4)damage[i-2]+=a/8000.;
        }
    }
    for(int i=0;i<2;i++){result[i]=hits[i];result[2+i]=imp[i];result[4+i]=roll[i];result[6+i]=height[i];}
    result[8]=touch;result[9]=overlap;result[10]=lead;result[11]=norm(B(m,d,3).v);
}
