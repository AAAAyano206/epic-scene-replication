"""Persistent thin-sheet deformation hooks for the V16 black vehicle."""
from __future__ import annotations

from pathlib import Path

import numpy as np


VERTEX_UNIFORMS = """
uniform vec4 metalA,metalB,oldMetalA;
"""

VERTEX_FUNCTION = r"""
vec3 thinSheet(vec3 q,vec4 state){
    // Local +X is right.  Only the painted skin and its stripe (roles 0 and 1) calls this function.
    float right=smoothstep(.70,.96,q.x);
    float left=smoothstep(.70,.96,-q.x);
    float front=smoothstep(.86,1.36,q.y)*(1.-smoothstep(2.10,2.33,q.y));
    float door=smoothstep(-1.63,-1.31,q.y)*(1.-smoothstep(1.22,1.53,q.y));
    float middle=smoothstep(.43,.79,q.z)*(1.-smoothstep(1.50,1.73,q.z));
    float roof=smoothstep(1.54,1.76,q.z);

    // A shallow dish and two superposed folds prevent the impact from reading
    // as a rubber warp.  Their 90–170 mm wavelengths follow the subdivided mesh.
    float dish=right*front*middle;
    float frontFold=sin((q.y-1.22)*36.+q.z*19.)*.54+sin(q.z*71.-q.y*11.)*.19;
    q.x-=state.x*dish*(.74+.26*frontFold);

    float ridge=q.y+q.z*.69-.36;
    float diagonal=exp(-94.*ridge*ridge)-.37*exp(-100.*(ridge-.116)*(ridge-.116));
    diagonal+=.32*exp(-8.*abs(q.y+.92))*sin((q.y-q.z)*23.);
    float doorDish=right*door*middle;
    q.x-=state.y*doorDish*(.72+.28*diagonal);

    // Roof bows retain broad support.  Narrow alternating valleys create the
    // visible plastic hinges between them instead of lowering a flat slab.
    float across=sin((q.x+.11)*23.)*.57+sin((q.y-.17)*15.)*.23;
    float roofBand=roof*smoothstep(-1.78,-1.43,q.y)*(1.-smoothstep(1.27,1.62,q.y));
    float bay=1.-smoothstep(.48,.83,abs(q.x));
    float bow=.5+.5*cos(9.72*(q.y-.14));
    q.z-=state.z*roofBand*bay*(.15+.48*bow+.29*across);
    float buckle=exp(-9.*abs(q.y+.25+(.98-q.z)*.57))*smoothstep(.5,1.,q.z);
    float transfer=smoothstep(.0219,.045,state.w);
    q.x+=state.w*transfer*left*door*middle*(.21*diagonal+.62*buckle-.28*exp(-11.*abs(q.y-1.13+.21*q.z)));

    // Aperture skew concentrates around A/B/C pillar-to-roof joints.  The
    // alternating term breaks the mathematically straight window header.
    float joints=max(exp(-22.*pow(abs(q.y-.58),2.)),max(exp(-24.*pow(abs(q.y+.27),2.)),exp(-18.*pow(abs(q.y+1.43),2.))));
    float header=roof*max(left*transfer,right)*joints;
    q.x-=sign(q.x)*state.w*header*(.73+.27*sin(q.z*67.+q.y*31.));
    q.z-=state.w*.34*header;
    return q;
}
"""

FRAGMENT_UNIFORMS = "uniform vec4 metalA,metalB;\n"
FRAGMENT_MARKS = r"""
if(car==0&&mode==1&&role==0){
    float side=smoothstep(.70,.98,local.x);
    float roof=smoothstep(1.52,1.78,local.z);
    float crease=noise(local.yz*vec2(21.,69.));
    float hinge=1.-smoothstep(.065,.18,abs(fract((local.y+local.z*.47)*5.7)-.5));
    float damage=clamp(metalB.x*side+metalB.y*roof+metalB.z*.22*roof,0.,1.);
    float bare=damage*smoothstep(.73,.94,crease)*hinge;
    c=mix(c,vec3(.22,.205,.18)*(.65+.35*noise(local.yz*73.)),bare*.62);
    float brokenClear=damage*smoothstep(.84,.96,noise(local.yz*vec2(7.,38.)));
    c=mix(c,vec3(.055,.034,.025),brokenClear*.27);
}
"""


def patch_vertex(source: str) -> str:
    assert "uniform vec2 column;" in source and "vec3 layer(vec3 c)" in source
    source = source.replace("uniform vec2 column;", "uniform vec2 column;\n" + VERTEX_UNIFORMS, 1)
    source = source.replace("vec3 layer(vec3 c) {", VERTEX_FUNCTION + "\nvec3 layer(vec3 c) {", 1)
    needle = "vec3 v=coord,p=coord,n=normal;"
    assert needle in source
    source = source.replace(needle, needle + "\n    if(mode==1&&car==0&&int(tag+.5)<=1){"
        "v=thinSheet(v,metalA);p=thinSheet(p,oldMetalA);"
        "vec3 t=normalize(cross(n,abs(n.z)<.8?vec3(0,0,1):vec3(1,0,0)));"
        "vec3 a=thinSheet(coord+.009*t,metalA)-v;"
        "vec3 b=thinSheet(coord+.009*cross(n,t),metalA)-v;"
        "n=normalize(cross(a,b));}", 1)
    return source


def patch_fragment(source: str) -> str:
    assert "uniform vec2 trim;" in source and "if(car==1)" in source
    source = source.replace("uniform vec2 trim;", "uniform vec2 trim;\n" + FRAGMENT_UNIFORMS, 1)
    source = source.replace("    if(car==1)", FRAGMENT_MARKS + "\n    if(car==1)", 1)
    return source


class Metal:
    """Upload two damage vectors per rendered sample without a new texture."""

    def __init__(self, root: Path, program) -> None:
        source = np.load(Path(root) / "panels" / "metal-state.npz", allow_pickle=False)
        self.a = source["metal_a"]
        self.b = source["metal_b"]
        assert self.a.shape == self.b.shape == (2150, 4)
        self.program = program

    def at(self, sample: int) -> None:
        self.program["metalA"].value = tuple(map(float, self.a[sample]))
        self.program["metalB"].value = tuple(map(float, self.b[sample]))
        previous = max(0, sample - 1)
        self.program["oldMetalA"].value = tuple(map(float, self.a[previous]))
