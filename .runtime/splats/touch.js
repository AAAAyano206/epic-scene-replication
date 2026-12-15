const touches=new Map();
let pinch;
function span(){
 const [a,b]=[...touches.values()];
 return Math.max(1,Math.hypot(a[0]-b[0],a[1]-b[1]));
}
canvas.onpointerdown=e=>{
 touches.set(e.pointerId,[e.clientX,e.clientY]);
 canvas.setPointerCapture(e.pointerId);
 if(touches.size===1)drag=[e.clientX,e.clientY,yaw,pitch];
 if(touches.size===2)pinch=[span(),distance];
 canvas.classList.add("drag");
};
canvas.onpointermove=e=>{
 if(!touches.has(e.pointerId))return;
 touches.set(e.pointerId,[e.clientX,e.clientY]);
 if(touches.size===2)distance=Math.max(3.6,Math.min(13,pinch[1]*pinch[0]/span()));
 else if(touches.size===1&&drag){
  yaw=drag[2]-(e.clientX-drag[0])*.008;
  pitch=Math.max(-.38,Math.min(.68,drag[3]+(e.clientY-drag[1])*.006));
 }
 draw();scheduleSort();
};
canvas.onpointerup=canvas.onpointercancel=e=>{
 touches.delete(e.pointerId);
 drag=touches.size===1?[...[...touches.values()][0],yaw,pitch]:null;
 if(!touches.size)canvas.classList.remove("drag");
 scheduleSort(true);
};
