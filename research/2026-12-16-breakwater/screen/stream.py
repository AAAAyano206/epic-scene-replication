"""Adapt the project's Vulkan temporal runner for one persistent 120 Hz sequence.
Read FP16 RGBA, 32-bit float depth and FP16 optical displacement from stdin.
The caller supplies OpenGL rows in bottom-up order. Return RGB8 on a dedicated FD.
"""
from pathlib import Path
from sys import argv
src=Path(argv[1]).read_text()
a=src.index('std::vector<char> read_exact(')
b=src.index('struct FrameSpec',a)
print('replacing runner IO',b-a)
helper=r"""
std::vector<char> read_exact(const fs::path& path, uint64_t expected) {
  std::vector<char> bytes(expected);
  if (std::fread(bytes.data(),1,expected,stdin)!=expected) fail("truncated image input");
  size_t row=expected/(size_t)std::stoi(std::getenv("INPUT_HEIGHT"));
  std::vector<char> tmp(row);
  for(size_t y=0;y<expected/2;y+=row){
     auto* left=bytes.data()+y;auto* right=bytes.data()+expected-row-y;
     std::memcpy(tmp.data(),left,row);std::memcpy(left,right,row);std::memcpy(right,tmp.data(),row);
  }
  return bytes;
}
void write_exact(const fs::path&,const void* data,uint64_t size) {
  static FILE* fd=fdopen(std::stoi(std::getenv("OUTPUT_FD")),"wb");
  auto* pixel=(const unsigned short*)data;
  std::vector<unsigned char> rgb(size/8*3);
  for(size_t i=0;i<size/8;i++) {
    for(int k=0;k<3;k++) {
      float x=_cvtsh_ss(pixel[i*4+k]);
      if(!std::isfinite(x)) fail("nonfinite NGX output");
      rgb[3*i+k]=(unsigned char)std::min(255.f,std::max(0.f,x*255.f+.5f));
    }
  }
  if(!fd||std::fwrite(rgb.data(),1,rgb.size(),fd)!=rgb.size()) fail("short pipe write");
  std::fflush(fd);
}
"""
src=src[:a]+helper+src[b:]
patch='1000.0f / 24.0f'
assert patch in src
src='#include <immintrin.h>\n#include <cmath>\n#include <cstdio>\n#include <cstdlib>\n'+src.replace(patch,'1000.0f / 120.0f')
Path('runout.cpp').write_text(src)
