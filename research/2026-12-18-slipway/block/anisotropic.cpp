// Exact anisotropic Gaussian projection with depth-sorted alpha compositing.
// Input point layout is documented by export_binary.py.  One camera line is:
// width height, 9 K floats, then the first three rows of a world-to-camera view.
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <thread>
#include <vector>

struct Point {
  float p[3], scale[3], q[4], rgb[3], opacity;
};
struct Projected {
  float z, x, y, a00, a01, a11, rgb[3], opacity;
  int left, right, top, bottom;
};
struct Pixel {
  float rgb[3] = {0, 0, 0};
  float depth = 0;
  float transmission = 1;
};

static inline void quaternion_matrix(const float *q, float r[9]) {
  float w=q[0],x=q[1],y=q[2],z=q[3];
  float n=std::sqrt(w*w+x*x+y*y+z*z); w/=n;x/=n;y/=n;z/=n;
  r[0]=1-2*(y*y+z*z);r[1]=2*(x*y-z*w);r[2]=2*(x*z+y*w);
  r[3]=2*(x*y+z*w);r[4]=1-2*(x*x+z*z);r[5]=2*(y*z-x*w);
  r[6]=2*(x*z-y*w);r[7]=2*(y*z+x*w);r[8]=1-2*(x*x+y*y);
}
static inline void matmul(const float a[9], const float b[9], float out[9]) {
  for(int i=0;i<3;i++)for(int j=0;j<3;j++){
    out[i*3+j]=0;for(int k=0;k<3;k++)out[i*3+j]+=a[i*3+k]*b[k*3+j];
  }
}

int main(int argc,char **argv){
  if(argc!=2)return 1;
  std::ifstream file(argv[1],std::ios::binary|std::ios::ate);
  if(!file||file.tellg()%sizeof(Point))return 2;
  std::vector<Point> points(file.tellg()/sizeof(Point));file.seekg(0);
  if(!file.read(reinterpret_cast<char*>(points.data()),points.size()*sizeof(Point)))return 3;
  int width,height;
  while(std::cin>>width>>height){
    float k[9],view[12];for(float &v:k)std::cin>>v;for(float &v:view)std::cin>>v;
    if(!std::cin||width<=0||height<=0)return 4;
    std::vector<Projected> visible;visible.reserve(points.size()/4);
    for(const auto &p:points){
      float cam[3];for(int i=0;i<3;i++)cam[i]=view[i*4+3]+view[i*4]*p.p[0]+view[i*4+1]*p.p[1]+view[i*4+2]*p.p[2];
      float z=cam[2];if(z<.25f||z>900.f)continue;
      float x=k[0]*cam[0]/z+k[2],y=k[4]*cam[1]/z+k[5];
      if(x<-500||x>width+500||y<-500||y>height+500)continue;
      float rotation[9],camera_rotation[9];quaternion_matrix(p.q,rotation);
      float rv[9]={view[0],view[1],view[2],view[4],view[5],view[6],view[8],view[9],view[10]};
      matmul(rv,rotation,camera_rotation);
      for(int col=0;col<3;col++)for(int row=0;row<3;row++)camera_rotation[row*3+col]*=p.scale[col];
      float j[6]={k[0]/z,0,-k[0]*cam[0]/(z*z),0,k[4]/z,-k[4]*cam[1]/(z*z)};
      float m[6]={};for(int row=0;row<2;row++)for(int col=0;col<3;col++)for(int t=0;t<3;t++)m[row*3+col]+=j[row*3+t]*camera_rotation[t*3+col];
      float c00=.30f,c01=0,c11=.30f;for(int t=0;t<3;t++){c00+=m[t]*m[t];c01+=m[t]*m[3+t];c11+=m[3+t]*m[3+t];}
      float determinant=c00*c11-c01*c01;if(determinant<=1e-8f)continue;
      float a00=-.5f*c11/determinant,a01=.5f*c01/determinant,a11=-.5f*c00/determinant;
      float dx=3.35f*std::sqrt(c00),dy=3.35f*std::sqrt(c11);
      int left=std::max(0,(int)std::floor(x-dx)),right=std::min(width-1,(int)std::ceil(x+dx));
      int top=std::max(0,(int)std::floor(y-dy)),bottom=std::min(height-1,(int)std::ceil(y+dy));
      if(left>right||top>bottom)continue;
      Projected value={z,x,y,a00,a01,a11,{p.rgb[0],p.rgb[1],p.rgb[2]},p.opacity,left,right,top,bottom};
      visible.push_back(value);
    }
    std::sort(visible.begin(),visible.end(),[](const auto&a,const auto&b){return a.z<b.z;});
    constexpr int tile=32;
    int tx=(width+tile-1)/tile,ty=(height+tile-1)/tile;
    std::vector<std::vector<int>> bins(tx*ty);
    for(int index=0;index<(int)visible.size();index++){
      const auto &g=visible[index];
      for(int by=g.top/tile;by<=g.bottom/tile;by++)for(int bx=g.left/tile;bx<=g.right/tile;bx++)bins[by*tx+bx].push_back(index);
    }
    std::vector<Pixel> pixels(width*height);std::atomic<int> next(0);
    auto worker=[&](){
      while(true){int which=next.fetch_add(1);if(which>=(int)bins.size())break;
        int bx=which%tx,by=which/tx,x0=bx*tile,x1=std::min(width,x0+tile),y0=by*tile,y1=std::min(height,y0+tile);
        for(int index:bins[which]){const auto &g=visible[index];
          int l=std::max(x0,g.left),r=std::min(x1-1,g.right),t=std::max(y0,g.top),b=std::min(y1-1,g.bottom);
          for(int y=t;y<=b;y++){float dv=(y+.5f)-g.y;float row=g.a11*dv*dv;float cross=2*g.a01*dv;
            for(int x=l;x<=r;x++){auto &pixel=pixels[y*width+x];if(pixel.transmission<.001f)continue;
              float du=(x+.5f)-g.x,e=g.a00*du*du+cross*du+row;if(e<-5.62f)continue;
              float alpha=std::min(.995f,g.opacity*std::exp(e)),weight=pixel.transmission*alpha;
              for(int c=0;c<3;c++)pixel.rgb[c]+=weight*g.rgb[c];pixel.depth+=weight*g.z;pixel.transmission*=1-alpha;
            }
          }
        }
      }
    };
    int count=3;
    if(const char *configured=std::getenv("SLIPWAY_THREADS"))count=std::max(1,std::atoi(configured));
    count=std::min(count,(int)std::max(1u,std::thread::hardware_concurrency()));
    std::vector<std::thread> workers;
    for(int i=0;i<count;i++)workers.emplace_back(worker);for(auto &thread:workers)thread.join();
    std::vector<uint8_t> rgba(width*height*4);std::vector<uint16_t> depth(width*height);
    for(size_t i=0;i<pixels.size();i++){auto &pixel=pixels[i];float alpha=1-pixel.transmission;
      for(int c=0;c<3;c++)rgba[i*4+c]=(uint8_t)std::clamp(pixel.rgb[c]/std::max(alpha,1e-6f)*255.f,0.f,255.f);
      rgba[i*4+3]=(uint8_t)std::clamp(alpha*255.f,0.f,255.f);
      float z=alpha>.001f?pixel.depth/alpha:650.f;depth[i]=(uint16_t)std::clamp(z/650.f*65535.f,0.f,65535.f);
    }
    std::fwrite(rgba.data(),1,rgba.size(),stdout);std::fwrite(depth.data(),2,depth.size(),stdout);std::fflush(stdout);
    std::cerr<<"visible="<<visible.size()<<" tiles="<<bins.size()<<"\n";
  }
}
