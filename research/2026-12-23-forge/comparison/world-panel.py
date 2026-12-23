from panel import panel, D
panel('world-grid',[(D/(a+'/outputs/'+f+'.mp4'),label) for a,f,label in [
    ('world2','physical-30','F    /   PHYSICS'),
    ('world','world','W1  /   WRONG CHANNEL'),
    ('world2','world','W2  /   CAMERA DEPTH'),
    ('world3','world','W3  /   DETAIL BOOST')]],30)
