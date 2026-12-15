// clang -O3 -fobjc-arc -framework Metal -framework Foundation trace.m -o trace
#import <Metal/Metal.h>
#import <Foundation/Foundation.h>
#include <simd/simd.h>
#include <sys/stat.h>
#include <time.h>
typedef uint32_t U;
typedef struct { U w,h,sample,spp,lights,seed; float exposure,spread; } Params;
static double now(void){return (double)clock_gettime_nsec_np(CLOCK_UPTIME_RAW)/1e9;}
#define check(t) if(!(t)) { NSLog(@"Failed at line %d: %s",__LINE__,#t); exit(2); }
static void readn(FILE *f,void *d,size_t n){check(fread(d,1,n,f)==n);}
int main(int argc,const char**argv){
 @autoreleasepool{
 check(argc>=7);
 double start=now();
 id<MTLDevice> dev=MTLCreateSystemDefaultDevice();
 check(dev.supportsRaytracing);
 id<MTLCommandQueue> queue=[dev newCommandQueue];
 NSString *src=[NSString stringWithContentsOfFile:@(argv[1]) encoding:NSUTF8StringEncoding error:nil];
 NSError *error=nil;
 MTLCompileOptions *opt=[MTLCompileOptions new];
 opt.mathMode=MTLMathModeFast;
 id<MTLLibrary> lib=[dev newLibraryWithSource:src options:opt error:&error];
 if(error)NSLog(@"%@",error); check(lib);
 id<MTLComputePipelineState> pipe=[dev newComputePipelineStateWithFunction:[lib newFunctionWithName:@"scene"] error:&error];
 if(!pipe) NSLog(@"%@",error); check(pipe);
 id<MTLComputePipelineState> outPipe=[dev newComputePipelineStateWithFunction:[lib newFunctionWithName:@"expose"] error:&error]; check(outPipe);
 if(getenv("COMPILE_ONLY"))return 0;
 FILE *f=fopen(argv[2],"rb"); check(f);
 U header[4];readn(f,header,sizeof(header));
 U nv=header[0],ng=header[1],nm=header[2],nl=header[3];
 fprintf(stderr,"V %u G %u M %u L %u\n",nv,ng,nm,nl);
 id<MTLBuffer> (^block)(NSUInteger)=^id<MTLBuffer>(NSUInteger n){id<MTLBuffer> b=[dev newBufferWithLength:MAX(n,16) options:MTLResourceStorageModeShared];check(b); readn(f,b.contents,n);return b;};
 id<MTLBuffer> groups=block(ng*8),verts=block(nv*32ull),mats=block(nm*48),lights=block(nl*32);
 fclose(f);
 MTLTextureDescriptor *td=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA8Unorm width:1024 height:1024 mipmapped:YES];
 td.textureType=MTLTextureType2DArray;td.arrayLength=7;td.storageMode=MTLStorageModeShared;td.usage=MTLTextureUsageShaderRead;
 id<MTLTexture>tex=[dev newTextureWithDescriptor:td];check(tex);
 FILE *tf=fopen(argv[3],"rb");check(tf); void *bytes=malloc(4194304);
 for(U j=0;j<7;++j){readn(tf,bytes,4194304);[tex replaceRegion:MTLRegionMake2D(0,0,1024,1024) mipmapLevel:0 slice:j withBytes:bytes bytesPerRow:4096 bytesPerImage:4194304];}
 free(bytes);fclose(tf);
 id<MTLCommandBuffer>cb=[queue commandBuffer];id<MTLBlitCommandEncoder> bl=[cb blitCommandEncoder];[bl generateMipmapsForTexture:tex];[bl endEncoding];[cb commit];
 NSMutableArray *all=[NSMutableArray arrayWithCapacity:ng];
 U *grp=(U*)groups.contents;
 for(U j=0;j<ng;++j){@autoreleasepool{
  MTLAccelerationStructureTriangleGeometryDescriptor *tri=[MTLAccelerationStructureTriangleGeometryDescriptor descriptor];
  tri.vertexBuffer=verts;tri.vertexBufferOffset=(NSUInteger)grp[j*2]*96;tri.vertexStride=32;
  tri.vertexFormat=MTLAttributeFormatFloat3;tri.triangleCount=grp[j*2+1];tri.opaque=YES;
  MTLPrimitiveAccelerationStructureDescriptor *pd=[MTLPrimitiveAccelerationStructureDescriptor descriptor];
  pd.geometryDescriptors=@[tri];
  MTLAccelerationStructureSizes sizes=[dev accelerationStructureSizesWithDescriptor:pd];
  id<MTLAccelerationStructure>as=[dev newAccelerationStructureWithSize:sizes.accelerationStructureSize];check(as);
  id<MTLBuffer>scratch=[dev newBufferWithLength:MAX(256,sizes.buildScratchBufferSize) options:MTLResourceStorageModePrivate];check(scratch);
  id<MTLCommandBuffer>cm=[queue commandBuffer];id<MTLAccelerationStructureCommandEncoder>en=[cm accelerationStructureCommandEncoder];
  [en buildAccelerationStructure:as descriptor:pd scratchBuffer:scratch scratchBufferOffset:0];[en endEncoding];[cm commit]; [all addObject:as];
  if(j==0||j+1==ng){[cm waitUntilCompleted];if(cm.error)NSLog(@"%@",cm.error);check(!cm.error);}
 }}
 FILE *timeline=fopen(argv[4],"rb");check(timeline);readn(timeline,header,sizeof(header));
 U nFrames=header[0],ni=header[1],spp=header[2],nc=header[3];
 U w=atoi(argv[6]),h=w/2; U rt=nc*16+ni*64;
 U pitch=(sizeof(MTLAccelerationStructureInstanceDescriptor)*ni+255)/256*256;
 U dataPitch=(rt+255)/256*256;
 id<MTLBuffer> rec=[dev newBufferWithLength:spp*dataPitch options:MTLResourceStorageModeShared];
 id<MTLBuffer> iBuf=[dev newBufferWithLength:pitch*spp options:MTLResourceStorageModeShared];
 MTLInstanceAccelerationStructureDescriptor *top=[MTLInstanceAccelerationStructureDescriptor descriptor];
 top.instancedAccelerationStructures=all;top.instanceCount=ni;top.instanceDescriptorBuffer=iBuf;
 top.usage=MTLAccelerationStructureUsagePreferFastBuild;
 MTLAccelerationStructureSizes sizes=[dev accelerationStructureSizesWithDescriptor:top];
 id<MTLAccelerationStructure> as=[dev newAccelerationStructureWithSize:sizes.accelerationStructureSize];
 id<MTLBuffer> sc=[dev newBufferWithLength:MAX(sizes.buildScratchBufferSize,256) options:MTLResourceStorageModePrivate];
 id<MTLBuffer> acc=[dev newBufferWithLength:w*h*16 options:MTLResourceStorageModePrivate],dest=[dev newBufferWithLength:w*h*3 options:MTLResourceStorageModeShared];
 check(as&&sc&&acc&&dest&&iBuf&&rec);
 fprintf(stderr,"%u frames %u instances %u spp / prep %.2f s, %zu MiB\n",nFrames,ni,spp,now()-start,(size_t)(dev.currentAllocatedSize>>20));
 setbuf(stdout,NULL);
 float exp=getenv("EXPOSURE")?atof(getenv("EXPOSURE")):1.f,spread=getenv("SPREAD")?atof(getenv("SPREAD")):1.f;
 for(U frame=0;frame<nFrames;frame++){@autoreleasepool{
  double t0=now(); U idx;readn(timeline,&idx,4);
  char name[1024],temp[1024];snprintf(name,sizeof(name),"%s/%05u.ppm",argv[5],idx);snprintf(temp,sizeof(temp),"%s.work",name);
  if(!getenv("FORCE")&&!access(name,F_OK)){fseek(timeline,rt*spp,SEEK_CUR);continue;}
  id<MTLCommandBuffer> cmd=[queue commandBuffer];
  Params p={w,h,0,spp,nl,idx,exp,spread};
  for(U s=0;s<spp;s++){
   float *r=rec.contents+s*dataPitch;readn(timeline,r,rt);
   MTLAccelerationStructureInstanceDescriptor *idsc=iBuf.contents+s*pitch;
   for(U j=0;j<ni;j++){
    float *m=r+nc*4+j*16;
    int k=(int)m[15]; check(k<(int)ng);
    idsc[j].accelerationStructureIndex=MAX(0,k);idsc[j].mask=k<0?0:255;
    idsc[j].options=MTLAccelerationStructureInstanceOptionOpaque;
    idsc[j].intersectionFunctionTableOffset=0;
    for(U c=0;c<4;c++)memcpy(&idsc[j].transformationMatrix.columns[c],m+c*4,12);
   }
   top.instanceDescriptorBufferOffset=s*pitch;
   id<MTLAccelerationStructureCommandEncoder>build=[cmd accelerationStructureCommandEncoder];
   [build buildAccelerationStructure:as descriptor:top scratchBuffer:sc scratchBufferOffset:0];[build endEncoding];
   p.sample=s;
   id<MTLComputeCommandEncoder> e=[cmd computeCommandEncoder];[e setComputePipelineState:pipe];[e setAccelerationStructure:as atBufferIndex:0];
   [e setBuffer:verts offset:0 atIndex:1];[e setBuffer:groups offset:0 atIndex:2];[e setBuffer:mats offset:0 atIndex:3];[e setBuffer:lights offset:0 atIndex:4];[e setBuffer:rec offset:s*dataPitch atIndex:5];[e setBuffer:acc offset:0 atIndex:6];[e setBytes:&p length:sizeof(p) atIndex:7];[e setTexture:tex atIndex:0];
   for(id<MTLResource>res in all)[e useResource:res usage:MTLResourceUsageRead];
   [e dispatchThreads:MTLSizeMake(w,h,1) threadsPerThreadgroup:MTLSizeMake(16,8,1)];[e endEncoding];
  }
  id<MTLComputeCommandEncoder> e=[cmd computeCommandEncoder];[e setComputePipelineState:outPipe];[e setBuffer:acc offset:0 atIndex:0];[e setBuffer:dest offset:0 atIndex:1];[e setBytes:&p length:sizeof(p) atIndex:2];[e dispatchThreads:MTLSizeMake(w,h,1) threadsPerThreadgroup:MTLSizeMake(16,8,1)];[e endEncoding];
  [cmd commit];[cmd waitUntilCompleted]; if(cmd.error)NSLog(@"%@",cmd.error);check(!cmd.error);
  FILE *out=fopen(temp,"wb");check(out);fprintf(out,"P6\n%u %u\n255\n",w,h); check(fwrite(dest.contents,1,w*h*3,out)==w*h*3);fclose(out);check(!rename(temp,name));
  printf("%05u %.4f %.2f\n",idx,now()-t0,now()-start);
 }}
 fclose(timeline);
 }
 return 0;
}
