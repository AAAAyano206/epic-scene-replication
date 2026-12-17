#include "sweep.cpp"
// The continuous pass uses all thirteen bodies. A checkpoint is only used for
// the search. The two selected dispatches are always replayed from rest at t=0.
double heading(V p,const double*q){return atan2(p[0]-q[0],q[1]-p[1]);}
int route(V p,const double*road,int n){
    int idx=0;double best=1e16;
    for(int j=0;j<n;j++){double a=road[3*j]-p[0],b=road[3*j+1]-p[1],s=a*a+b*b;if(s<best){idx=j;best=s;}}
    return idx;
}
extern "C" void live(mjModel*m,mjData*d,int first,int end,int n,const double*road,const double*controls,const double*op,double*hist,double*frames,double*leads,double*pulses,double*summary){
    mj_forward(m,d);
    double*steer=hist,*damage=hist+13,*travel=hist+26,*side=hist+39;
    double contact[2]={-1,-1},imp[2]={},roll[2]={},height[2]={},touch=0,overlap=0,peak=0,vend=0,other=0,old=0,escape=0;
    for(int t=first;t<end;t++){
        mju_zero(d->qfrc_applied,m->nv);
        B b(m,d,3),gold(m,d,1),blue(m,d,2);
        double time=t*dt;
        int ia=route(gold.p,road,n),ib=route(blue.p,road,n);
        double s=(road[3*ia+2]+road[3*ib+2])*.5;
        const double*ctrl=controls+10*(int)round(s*20);
        double belt[4]={};
        if(frames&&t%2==0){
            for(int j=0;j<13;j++){
                B c(m,d,j+1);double*f=frames+t/2*143+j*11;
                auto p=j==2?c.p-c.z*1.4:c.p;
                for(int k=0;k<3;k++)f[k]=p[k];
                f[3]=atan2(-c.y[0],c.y[1]);f[4]=atan2(c.y[2],hypot(c.y[0],c.y[1]));f[5]=atan2(-c.x[2],c.z[2]);
                f[6]=travel[j];f[7]=steer[j];f[8]=damage[j];f[9]=side[j];f[10]=norm(c.v);
            }
        }
        for(int j=0;j<13;j++){
            if(j==2)continue;
            B c(m,d,j+1);
            double yaw=0,v=0;
            if(j<2){yaw=heading(c.p,ctrl+j*2);v=ctrl[4+j];}
            if(j==3||j==4){const double screen=(j==3?20.:31.);double here=road[route(c.p,road,n)*3+2];
                if(c.p[1]<0)here=c.p[1];
                double goal=s-screen;
                yaw=heading(c.p,controls+10*(int)round(clamp(here+.15*(goal-here),0.,1250.)*20)+6+(j-3)*2);
                v=clamp(hypot(b.v[0],b.v[1])+.61*(goal-here),0.,30.);}
            if(j>=5){
                const double*u=op+(j-5)*4;
                yaw=u[0];v=(time>u[1]&&time<u[2])?u[3]:0;
            }
            if(j>=3&&damage[j]>.20){yaw=atan2(-c.y[0],c.y[1]);v=0;}
            // Apply sustained countersteer on exit. Never write body transforms.
            double assist=clamp((time-53.15)*2.2,0.,1.);
            if(j<2){
                double err=remainder(yaw-atan2(-c.y[0],c.y[1]),2*M_PI);
                c.torque(assist*clamp(op[33]*err-13000.*c.w[2],-op[34],op[34]));
                v+=assist*op[35];
            }
            drive(c,yaw,v,steer[j],damage[j],j>=3);
            travel[j]+=dot(c.v,c.y)*dt;
            if(j>=11){
                int k=j-11;roll[k]=max(roll[k],acos(clamp(c.z[2],-1.,1.)));height[k]=max(height[k],c.p[2]);
                escape=max(escape,min(abs(c.p[0]-340),abs(c.p[1]-640)));
            }
        }
        for(int i=0;i<2;i++){
            B&c=i==0?gold:blue;
            V p=c.p-c.y*2.64+c.z*.54,q=b.p+b.x*(i==0?-1.22:1.22)+b.y*1.53-b.z*.85;
            double length=norm(p-q);peak=max(peak,length);V axis=(p-q)*(1/max(.00001,length));belt[i+2]=length;
            double rest=op[32];
            if(length>rest){
                belt[i]=clamp(85000.*(length-rest)+8500.*dot(c.vel(p)-b.vel(q),axis),0.,125000.);
                V z=axis*belt[i];b.force(z,q);c.force(z*(-1),p);
                double steer=clamp((time-53.15)*2.2,0.,1.);
                V arm=p-c.o;
                c.torque(steer*op[36]*clamp(arm[0]*z[1]-arm[1]*z[0],-75000.,75000.));
            }
            for(int j=3;j<13;j++){
                if(!frames&&j<11)continue;
                B cop(m,d,j+1);
                if(norm(p-cop.p)>11)continue;
                for(int k=0;k<=18;k++){
                    V delta=p+(q-p)*(k/18.)-cop.p;
                    if(abs(dot(delta,cop.x))<1.0&&abs(dot(delta,cop.y))<2.525&&abs(dot(delta,cop.z)-.8)<.75){overlap+=dt;break;}
                }
            }
        }
        if(leads&&t%2==0)memcpy(leads+t/2*4,belt,sizeof(belt));
        shoe(b);vend=norm(b.v);
        mj_step(m,d);
        for(int l=0;l<d->ncon;l++){
            auto&con=d->contact[l];int i=m->geom_bodyid[con.geom1]-1,j=m->geom_bodyid[con.geom2]-1;
            if(i>j)swap(i,j);if(i<0||i==j)continue;
            double f[6];mj_contactForce(m,d,l,f);double a=abs(f[0])*dt;
            if(i<2&&j>=11)touch+=a;
            if(i==2&&j>=11&&a>1){if(contact[j-11]<0)contact[j-11]=time;imp[j-11]+=a;}
            if(i>=3&&j>=11&&time<min(op[25],op[29])+3)other+=a;
            if(i<2&&j<=2)old+=a;
            for(int k:{i,j}){
                damage[k]=min(1.,damage[k]+a/(k==2?5e5:(k>2?8e3:3e5)));
                B c(m,d,k+1);V q=xyz(con.pos)-c.p;double x=dot(q,c.x),y=dot(q,c.y);side[k]=abs(x)>abs(y)?copysign(1.,x):0.;
            }
            if(pulses&&a>0){
                double*z=pulses+(t*169+13*i+j)*5;z[0]+=a;
                if(a>z[1]){z[1]=a;memcpy(z+2,con.pos,3*sizeof(double));}
            }
        }
    }
    for(int j=0;j<2;j++){summary[j]=contact[j];summary[j+2]=imp[j];summary[j+4]=roll[j];summary[j+6]=height[j];}
    summary[8]=touch;summary[9]=overlap;summary[10]=peak;summary[11]=vend;summary[12]=other;summary[13]=old;summary[14]=escape;
}
