// ARM NEON implementation of a radial exposure falloff and moving print grain.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>
#include <arm_neon.h>
extern "C" void grain(uint8_t* img,int w,int h,uint32_t seed,float strength,float amount) {
    static std::vector<uint8_t> vign;
    static std::vector<int8_t> noise;
    static int width=0,height=0;
    if(width!=w||height!=h){
        width=w;height=h;vign.resize(w*h);
        for(int j=0;j<h;++j)for(int i=0;i<w;++i){
            float y=2.f*j/(h-1)-1,x=(2.f*i/(w-1)-1)*.82f;
            float r=std::min(1.f,std::max(0.f,(sqrtf(x*x+y*y)-.33f)/.92f));
            vign[j*w+i]=uint8_t(.5f+256*strength*r*r);
        }
        noise.resize((1<<18)+16);uint32_t x=261215;
        auto rng=[&](){
            x^=x<<13;x^=x>>17;x^=x<<5;
            return float(x&65535)/65536-.5f;
        };
        for(int i=0;i<(1<<18);++i)noise[i]=int8_t(roundf(510.f*amount*(rng()+rng()+rng())));
        for(int i=0;i<16;++i)noise[i+(1<<18)]=noise[i];
    }
    int i=0;
    for(;i+16<=w*h;i+=16){
        uint8x16x3_t rgb=vld3q_u8(img+3*i);
        uint8x16_t v=vld1q_u8(&vign[i]);
        int8x16_t n=vld1q_s8(&noise[(i+seed*2309)&((1<<18)-1)]);
        for(int k=0;k<3;k++){
            uint8x16_t c=rgb.val[k];
            uint16x8_t lo=vmull_u8(vget_low_u8(c),vget_low_u8(v));
            uint16x8_t hi=vmull_high_u8(c,v);
            uint8x16_t fall=vrshrn_high_n_u16(vrshrn_n_u16(lo,8),hi,8);
            c=vsubq_u8(c,fall);
            c=vqaddq_u8(c,vreinterpretq_u8_s8(vmaxq_s8(n,vdupq_n_s8(0))));
            rgb.val[k]=vqsubq_u8(c,vreinterpretq_u8_s8(vmaxq_s8(vnegq_s8(n),vdupq_n_s8(0))));
        }
        vst3q_u8(img+3*i,rgb);
    }
}
