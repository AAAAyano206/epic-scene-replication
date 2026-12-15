// Orthographically rasterise both outer skins onto the same plane.
#include <cmath>
#include <algorithm>
extern "C" void skin(float *v, int count, float *m, int nx, int ny, float scale, float side, float *z){
 for(int t=0;t<count;++t,v+=24){
  float x[3],y[3],d[3];
  for(int j=0;j<3;j++){
   float *p=v+j*8;
   auto dot=[&](int r){float *q=m+r*4;return q[0]*p[0]+q[1]*p[1]+q[2]*p[2]+q[3];};
   d[j]=side*dot(0);x[j]=dot(1)*scale+nx/2;y[j]=dot(2)*scale;
  }
  float area=(y[1]-y[2])*(x[0]-x[2])+(x[2]-x[1])*(y[0]-y[2]);
  if(std::abs(area)<1e-7f)continue;
  int x0=std::max(0,(int)ceilf(std::min({x[0],x[1],x[2]}))),x1=std::min(nx-1,(int)floorf(std::max({x[0],x[1],x[2]})));
  int y0=std::max(0,(int)ceilf(std::min({y[0],y[1],y[2]}))),y1=std::min(ny-1,(int)floorf(std::max({y[0],y[1],y[2]})));
  for(int j=y0;j<=y1;++j)for(int i=x0;i<=x1;++i){
   float a=((y[1]-y[2])*(i-x[2])+(x[2]-x[1])*(j-y[2]))/area;
   float b=((y[2]-y[0])*(i-x[2])+(x[0]-x[2])*(j-y[2]))/area;
   if(a<0||b<0||a+b>1)continue;
   float h=d[0]*a+d[1]*b+d[2]*(1-a-b);
   z[j*nx+i]=std::max(z[j*nx+i],h);
  }
 }
}
