"""30 Hz same-instant experiment. Keep the light from Cosmos and test physical detail transfer."""
from guide import d,source,soft,dil,W,H
import numpy as np,cv2 as cv, subprocess as sp
def main():
    slot=d/'seat'
    m=np.load(slot/'ids.npz')['ids'];p=np.load(slot/'parts.npz')['parts']
    raw=source(d/'outputs/seat.mp4');structure=source(slot/'base-120.mp4')
    proc=sp.Popen(['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','30','-i','-','-an','-c:v','libx264','-crf','14','-preset','fast','-threads','2','-pix_fmt','yuv420p','-movflags','+faststart',str(d/'outputs/transfer.mp4')],stdin=sp.PIPE)
    for n in range(120):
        frame=raw(n).astype('f')
        a=structure(4*n).astype('f')
        org=m[n];parts=p[n]
        # Use native pixels in linear light for low-frequency vehicle illumination.
        # Take only low frequencies of generated lights, never a second set of hard edges.
        metal=(org==3)|(org==4)
        a=np.maximum(0.,a*[1.03,.944,.862]-3.).astype('f')
        illum=soft((frame/255.)**2.2,7)
        carrier=soft((a/255.)**2.2,7)
        gain=np.clip((.017+illum)/(.017+carrier),.26,2.45)
        cool=a*gain**.36
        bright=soft(np.clip(frame-soft(frame,11.),0,130),3.)
        cool+=bright*metal[:,:,None]*.22
        # Preserve chipped steel and coherent wheel detail, and direct light from police beacons.
        liner=np.where((parts==1)|(parts==2),.95,np.where(parts==3,.86,.72))
        body=cool*liner[:,:,None]+a*(1-liner[:,:,None])
        redblue=np.maximum(frame[:,:,0]-frame[:,:,1],frame[:,:,2]-frame[:,:,1])
        active=(redblue>46)&(np.max(frame,axis=2)>148)&metal
        body+=soft(active,2.)[:,:,None]*np.clip(soft(frame,2.)-body,0,135)*.85
        # Fixed geometry for tow vehicles, safe, cables, police car, divider and traffic barrels.
        hard=((org>0)&(org<5))|(org==8)|(org==9)|(org==11)
        mix=soft(hard,.91)
        mix[org==9]=1.
        result=frame+(body-frame)*mix[:,:,None]
        # Contact is evaluated from depth-controlled road lighting at 30 Hz.
        road=(org==5)
        aperture=soft(dil(org==4,16),6.)*road
        result*=1-.31*aperture[:,:,None]*np.clip((162.-frame)/100.,0,1.)
        proc.stdin.write(np.clip(result,0,255).astype('uint8').tobytes())
    proc.stdin.close();assert proc.wait()==0
if __name__=='__main__':main()
