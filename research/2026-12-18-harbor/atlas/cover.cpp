// Depth-tested texture lookup on a fixed mesh. No gradient estimation or geometry fitting.
#include <cmath>
#include <algorithm>
#include <cstdint>
using std::abs;
constexpr int W=1280,H=720,N=W*H;
static inline float bound(float a){return std::min(1.f,std::max(a,0.f));}
struct Sum {
    float w=0,b=0,g=0,r=0;
    int count=0;
    void add(float weight,const uint8_t *p,float dx,float dy) {
        ++count;w+=weight;
        auto channel=[&](int c){
            auto q=p+c;
            return weight*((1.f-dy)*((1.f-dx)*q[0]+dx*q[3])+dy*((1.f-dx)*q[3*W]+dx*q[3*W+3]));
        };
        b+=channel(0);g+=channel(1);r+=channel(2);
    }
    void save(uint8_t *out){
        if(w>0.f){out[0]=std::min(255.f,b/w+.5f);out[1]=std::min(255.f,g/w+.5f);out[2]=std::min(255.f,r/w+.5f);}
    }
};
extern "C" void render(const float* points,const float* rig,const uint8_t* maps,const float* depth,const uint8_t* sem,const uint8_t* outsem,uint8_t* colors,uint8_t* scores,int count,int sources,int split,int oblique,int mode){
    for(int i=0;i<count;i++) {
        const float* p=points+i*3;
        auto score=scores+4*i;
        auto rgb=colors+6*i;
        float x=p[0],y=p[1],z=p[2];
        if(!std::isfinite(x)||y>250||y<-.1f) continue;
        Sum prior,side,low;
        bool building=outsem[i]!=0;
        for(int m=0;m<sources;m++){
            const float* a=rig+13*m;
            float d=a[8]*x+a[9]*y+a[10]*z+a[11];
            if(d<.3f)continue;
            float fx=a[12],f=fx/d;
            float u=f*(a[0]*x+a[1]*y+a[2]*z+a[3])+639.5f;
            float v=f*(a[4]*x+a[5]*y+a[6]*z+a[7])+359.5f;
            if(u<=1||v<=1||u>=1278||v>=718)continue;
            int ix=int(u+.5f),iy=int(v+.5f),idx=m*N+iy*W+ix;
            if((bool(sem[idx])!=building)||std::abs(depth[idx]-d)>std::min(1.2f,.075f+.009f*d))continue;
            // Low cameras generated pedestrians. Only borrow walls above head height.
            if(m>=oblique&&mode==0&&(!building||y<2.65f))continue;
            if(m>=oblique&&mode>0){
                // Image-space exclusions for the 6 old Atlas witnesses. Avoid
                // baking the group, bicycles and moving traffic into the street.
                constexpr int xr[6][6]={{525,620,315,395,261,320},
                    {494,595,315,395,224,315},{450,560,313,398,202,312},
                    {398,506,294,379,136,282},{325,457,153,252,0,0},
                    {259,375,152,245,0,0}};
                const int *r=xr[m-oblique];
                if((ix>=r[0]&&ix<=r[1]&&iy>=r[2]&&iy<=r[3]) ||
                   (ix<r[4]&&iy>=r[5]&&iy<=417)||
                   (m>=oblique+4&&ix>1130&&iy<235)) continue;
            }
            float t=std::min(std::min(u,1279-u),std::min(v,719-v));
            float quality=bound(t/70.f)*(.28f+.72f*bound(t/320.f));
            float res=(f+2.f)/20.f;
            float w=quality*quality*res*res;
            if(mode==2) {float q=w*w;w=q*q;}
            int k=m*N+int(v)*W+int(u);
            (m<split?prior:(m<oblique?side:low)).add(w,maps+3*k,u-int(u),v-int(v));
        }
        score[0]=prior.count;score[1]=side.count;score[2]=low.count;
        prior.save(rgb);
        auto combine=[](Sum &a,Sum &b,float factor){
            a.w+=b.w*factor;a.b+=b.b*factor;a.g+=b.g*factor;a.r+=b.r*factor;
        };
        // Preserve the main projection in overlap. Low views only fill missing surfaces.
        combine(prior,side,1.f);
        if(!prior.count&&!side.count) {combine(prior,low,1.f);score[3]=low.count>0;}
        prior.save(rgb+3);
    }
}
