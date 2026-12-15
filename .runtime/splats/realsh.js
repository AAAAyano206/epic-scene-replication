const halves=Float32Array.from({length:65536},(_,i)=>{
 const exponent=i>>10&31,m=i&1023;
 return (i>>15?-1:1)*(exponent?(1+m/1024)*2**(exponent-15):m*2**-24);
});
function shade(s,eye) {
 const {base,v,h}=s, sh=new Float32Array(15);
 for (let a=0,k=0;a<v.length;a+=14,k+=45) {
  let x=base[a]-eye[0],y=base[a+1]-eye[1],z=base[a+2]-eye[2];
  const r=1/Math.sqrt(x*x+y*y+z*z);
  x*=r;y*=r;z*=r;
  let xx=x*x,yy=y*y,zz=z*z;
  sh[0]=-.48860251*y;sh[1]=.48860251*z;sh[2]=-.48860251*x;
  sh[3]=1.09254843*x*y;sh[4]=-1.09254843*y*z;sh[5]=.31539156*(2*zz-xx-yy);sh[6]=-1.09254843*x*z;sh[7]=.54627422*(xx-yy);
  sh[8]=-.59004359*y*(3*xx-yy);sh[9]=2.89061144*x*y*z;sh[10]=-.45704580*y*(4*zz-xx-yy);
  sh[11]=.37317633*z*(2*zz-3*xx-3*yy);sh[12]=-.45704580*x*(4*zz-xx-yy);sh[13]=1.44530572*z*(xx-yy);sh[14]=-.59004359*x*(xx-3*yy);
  for(let ch=0;ch<3;ch++){
   let c=base[a+11+ch];
   for(let j=0;j<15;j++)c+=halves[h[k+3*j+ch]]*sh[j];
   v[a+11+ch]=Math.min(1,Math.max(0,c));
  }
 }
 gl.bindBuffer(gl.ARRAY_BUFFER,dataBuffer);
 gl.bufferSubData(gl.ARRAY_BUFFER,0,v);
}
