"""Dense deterministic street grid for the Switchyard pursuit.

The static set uses metres, Z=0 as the road surface, and exposes only
``build()``. Moving vehicles and breakable props belong to other modules.
"""

from __future__ import annotations

import importlib.util
import math
import os
import random
import sys
from pathlib import Path

import bpy

COLLECTION_NAME = "SWITCHYARD_CITY_STATIC"
X_STREETS = (0.0, 170.0, 340.0, 510.0, 680.0)
Y_STREETS = (0.0, 150.0, 300.0, 470.0, 640.0)
ROAD_HALF_WIDTH = 14.0
BLOCK_INSET = 19.0
WORLD_X = (-185.0, 865.0)
WORLD_Y = (-165.0, 825.0)
ROUTE = ((0.0, -120.0), (0.0, 300.0), (340.0, 300.0),
         (340.0, 640.0), (830.0, 640.0))
TURN_CENTRES = ((0.0, 300.0), (340.0, 300.0),
                (340.0, 640.0), (680.0, 640.0))

_UPSTREAM = Path(os.environ.get(
    "SWITCHYARD_LEGACY_STREET",
    Path(__file__).parents[2] / "2026-12-17-breakline" / "street" / "street.py",
)).resolve()
if not _UPSTREAM.is_file():
    raise FileNotFoundError(f"SWITCHYARD_LEGACY_STREET does not exist: {_UPSTREAM}")
_SPEC = importlib.util.spec_from_file_location("switchyard_street_primitives", _UPSTREAM)
assert _SPEC and _SPEC.loader
_legacy = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _legacy
_SPEC.loader.exec_module(_legacy)
_material = _legacy._material
_wet_asphalt = _legacy._wet_asphalt
_pbr_facade = _legacy._pbr_facade
_glass = _legacy._glass
_mesh_object = _legacy._mesh_object
_quad = _legacy._quad
_box_faces = _legacy._box_faces
ASSET_DIR = _legacy.ASSET_DIR

RESERVED_ZONES = (
    (-12, 2, 304, 314), (164, 174, 308, 315), (347, 353, 318, 342),
    (344, 355, 644, 654), (500, 520, 649, 655), (4, 35, 311, 316),
)


def _materials():
    asphalt=_wet_asphalt()
    bsdf=asphalt.node_tree.nodes.get("Principled BSDF")
    base=bsdf.inputs["Base Color"]
    if base.is_linked:
        source=base.links[0].from_socket;asphalt.node_tree.links.remove(base.links[0])
        darken=asphalt.node_tree.nodes.new("ShaderNodeMixRGB");darken.blend_type="MULTIPLY";darken.inputs[0].default_value=1
        darken.inputs[2].default_value=(.31,.34,.35,1)
        asphalt.node_tree.links.new(source,darken.inputs[1]);asphalt.node_tree.links.new(darken.outputs[0],base)
    for node in asphalt.node_tree.nodes:
        if node.bl_idname=="ShaderNodeMapRange":
            node.inputs["To Min"].default_value=.47;node.inputs["To Max"].default_value=.79
    # Wet channels run through a much rougher road crown. Use metre-space
    # noise for patches and keep the existing photographic material underneath.
    nodes=asphalt.node_tree.nodes;links=asphalt.node_tree.links
    tex=nodes.new("ShaderNodeTexCoord")
    worn=nodes.new("ShaderNodeTexNoise");worn.inputs["Scale"].default_value=1.6;worn.inputs["Detail"].default_value=6
    links.new(tex.outputs["Object"],worn.inputs["Vector"])
    grain=nodes.new("ShaderNodeBump");grain.inputs["Strength"].default_value=.41;grain.inputs["Distance"].default_value=.034
    normal=bsdf.inputs["Normal"]
    if normal.is_linked:links.new(normal.links[0].from_socket,grain.inputs["Normal"])
    links.new(worn.outputs[0],grain.inputs["Height"]);links.new(grain.outputs["Normal"],normal)
    walk=_material("SY wet aggregate sidewalk",(.075,.078,.074),.01,.62)
    nodes=walk.node_tree.nodes;links=walk.node_tree.links;walk_bsdf=nodes.get("Principled BSDF")
    noise=nodes.new("ShaderNodeTexNoise");noise.inputs["Scale"].default_value=5.5;noise.inputs["Detail"].default_value=5
    ramp=nodes.new("ShaderNodeValToRGB");ramp.color_ramp.elements[0].color=(.035,.038,.036,1);ramp.color_ramp.elements[1].color=(.135,.14,.13,1)
    bump=nodes.new("ShaderNodeBump");bump.inputs["Strength"].default_value=.24;bump.inputs["Distance"].default_value=.025
    links.new(noise.outputs["Fac"],ramp.inputs["Fac"]);links.new(ramp.outputs["Color"],walk_bsdf.inputs["Base Color"])
    links.new(noise.outputs["Fac"],bump.inputs["Height"]);links.new(bump.outputs["Normal"],walk_bsdf.inputs["Normal"])
    shopglass=_glass("SY shopfront glass",(.025,.037,.032));shop_bsdf=shopglass.node_tree.nodes.get("Principled BSDF")
    shop_bsdf.inputs["Metallic"].default_value=.04;shop_bsdf.inputs["Roughness"].default_value=.29
    if "Coat Weight" in shop_bsdf.inputs:shop_bsdf.inputs["Coat Weight"].default_value=.22
    return {
        "asphalt": asphalt,
        "patch": _material("SY oxidised asphalt repairs", (.013, .017, .019), .02, .37),
        "walk": walk,
        "curb": _material("SY stained curb stone", (.32, .315, .29), 0, .43),
        "white": _material("SY worn road white", (.56, .555, .49), 0, .42),
        "yellow": _material("SY worn road yellow", (.61, .365, .045), 0, .40),
        "iron": _material("SY dark street iron", (.025, .028, .029), .74, .28),
        "brick": _pbr_facade("SY photographed dark masonry", "stone_brick_wall_001", (.18, .065, .04), .17),
        "concrete": _pbr_facade("SY photographed concrete", "concrete_tile_facade", (.225, .23, .225), .14),
        "stone": _material("SY soot stained limestone", (.29, .275, .235), 0, .58),
        "dark": _material("SY charcoal rainscreen", (.035, .041, .044), .43, .31),
        "glass": _glass("SY office glass", (.035, .063, .072)),
        "litglass": _material("SY occasional lit windows", (.12, .073, .032), .08, .24,
                              emission=(1.0, .43, .16, .28)),
        "shopglass": shopglass,
        "roof": _material("SY tar and roof plant", (.077, .084, .086), .22, .63),
        "awning": _material("SY muted shop awning", (.25, .035, .019), 0, .72),
        "sign": _material("SY warm sign boxes", (.14, .054, .015), .04, .30,
                          emission=(1.0, .22, .04, 1.25)),
        "signal": _material("SY signal housing", (.006, .008, .008), .25, .34),
        "red": _material("SY signal red", (.20, .006, .003), .0, .20,
                         emission=(1.0, .012, .004, 1.8)),
        "green": _material("SY signal green", (.002, .13, .025), .0, .20,
                           emission=(.01, 1.0, .10, 1.8)),
        "leaf": _material("SY rain-dark leaves", (.021, .087, .027), 0, .58),
        "skin": _material("SY distant skin", (.31, .19, .12), 0, .76),
        "cloth": _material("SY dark blue coats", (.018, .038, .073), 0, .78),
        "tyre": _material("SY parked tyre", (.006, .007, .008), 0, .82),
        "silver": _material("SY parked silver", (.20, .22, .225), .70, .25),
        "redcar": _material("SY parked burgundy", (.20, .009, .007), .60, .24),
        "navy": _material("SY parked navy", (.008, .019, .052), .64, .23),
        "whitecar": _material("SY parked pearl", (.42, .43, .41), .52, .29),
    }


def _reserved(x, y, margin=1.0):
    return any(x0-margin <= x <= x1+margin and y0-margin <= y <= y1+margin
               for x0, x1, y0, y1 in RESERVED_ZONES)


def _road_grid(collection, mats, rng):
    road, slabs, curbs = ([], []), ([], []), ([], [])
    # A dark underlay catches every space outside the modelled blocks and road
    # ends. It prevents world-background leaks in long-lens and aerial views.
    _box_faces(road,(sum(WORLD_X)/2,sum(WORLD_Y)/2,-.34),(1800,1800,.50))
    for x in X_STREETS:
        _box_faces(road, (x, sum(WORLD_Y)/2, -.09),
                   (ROAD_HALF_WIDTH*2, WORLD_Y[1]-WORLD_Y[0], .18))
    # Split east-west roads at north-south corridors. This removes coplanar
    # overlap that previously appeared as large light/dark intersection tiles.
    horizontal=((WORLD_X[0],X_STREETS[0]-ROAD_HALF_WIDTH),)+tuple(
        (a+ROAD_HALF_WIDTH,b-ROAD_HALF_WIDTH) for a,b in zip(X_STREETS[:-1],X_STREETS[1:]))+((X_STREETS[-1]+ROAD_HALF_WIDTH,WORLD_X[1]),)
    for y in Y_STREETS:
        for x0,x1 in horizontal:
            _box_faces(road,((x0+x1)/2,y,-.09),(x1-x0,ROAD_HALF_WIDTH*2,.18))
    xb=(WORLD_X[0],)+X_STREETS+(WORLD_X[1],)
    yb=(WORLD_Y[0],)+Y_STREETS+(WORLD_Y[1],)
    for x0,x1 in zip(xb[:-1],xb[1:]):
        for y0,y1 in zip(yb[:-1],yb[1:]):
            left,right=x0+ROAD_HALF_WIDTH,x1-ROAD_HALF_WIDTH
            bottom,top=y0+ROAD_HALF_WIDTH,y1-ROAD_HALF_WIDTH
            if right<=left or top<=bottom:continue
            _box_faces(slabs,((left+right)/2,(bottom+top)/2,.09),(right-left,top-bottom,.18))
            _box_faces(curbs,((left+right)/2,bottom,.18),(right-left-7,.28,.30))
            _box_faces(curbs,((left+right)/2,top,.18),(right-left-7,.28,.30))
            _box_faces(curbs,(left,(bottom+top)/2,.18),(.28,top-bottom-7,.30))
            _box_faces(curbs,(right,(bottom+top)/2,.18),(.28,top-bottom-7,.30))
    _mesh_object("connected wet street grid",*road,mats["asphalt"],collection)
    _mesh_object("continuous raised sidewalk blocks",*slabs,mats["walk"],collection)
    _mesh_object("open corner granite curbs",*curbs,mats["curb"],collection)

    white,yellow,crossing,repairs=([],[]),([],[]),([],[]),([],[])
    for x in X_STREETS:
        for y in range(int(WORLD_Y[0]),int(WORLD_Y[1]),13):
            if any(abs(y-c)<18 for c in Y_STREETS):continue
            for offset in (-7.0,7.0):
                _quad(white,(x+offset-.045,y,.015),(x+offset+.045,y,.015),
                      (x+offset+.045,y+5.4,.015),(x+offset-.045,y+5.4,.015))
        segments=(WORLD_Y[0],)+Y_STREETS+(WORLD_Y[1],)
        for a,b in zip(segments[:-1],segments[1:]):
            a+=20;b-=20
            for off in (-.15,.15):_quad(yellow,(x+off-.045,a,.014),(x+off+.045,a,.014),(x+off+.045,b,.014),(x+off-.045,b,.014))
    for y in Y_STREETS:
        for x in range(int(WORLD_X[0]),int(WORLD_X[1]),13):
            if any(abs(x-c)<18 for c in X_STREETS):continue
            for offset in (-7.0,7.0):
                _quad(white,(x,y+offset-.045,.016),(x+5.4,y+offset-.045,.016),
                      (x+5.4,y+offset+.045,.016),(x,y+offset+.045,.016))
        segments=(WORLD_X[0],)+X_STREETS+(WORLD_X[1],)
        for a,b in zip(segments[:-1],segments[1:]):
            a+=20;b-=20
            for off in (-.15,.15):_quad(yellow,(a,y+off-.045,.014),(b,y+off-.045,.014),(b,y+off+.045,.014),(a,y+off+.045,.014))
    for x in X_STREETS:
        for y in Y_STREETS:
            for side in (-1,1):
                for stripe in range(-6,7,2):
                    _quad(crossing,(x+stripe-.65,y+side*17-1.7,.02),(x+stripe+.65,y+side*17-1.7,.02),
                          (x+stripe+.65,y+side*17+1.7,.02),(x+stripe-.65,y+side*17+1.7,.02))
                    _quad(crossing,(x+side*17-1.7,y+stripe-.65,.02),(x+side*17+1.7,y+stripe-.65,.02),
                          (x+side*17+1.7,y+stripe+.65,.02),(x+side*17-1.7,y+stripe+.65,.02))
    for index in range(115):
        if index%2:
            x=rng.choice(X_STREETS)+rng.uniform(-11,11);y=rng.uniform(*WORLD_Y);dx,dy=rng.uniform(.3,1.0),rng.uniform(1.2,3.8)
        else:
            x=rng.uniform(*WORLD_X);y=rng.choice(Y_STREETS)+rng.uniform(-11,11);dx,dy=rng.uniform(1.2,3.8),rng.uniform(.3,1.0)
        _quad(repairs,(x-dx,y-dy,.008),(x+dx,y-dy*.8,.008),(x+dx*.8,y+dy,.008),(x-dx*.7,y+dy*.85,.008))
    arrows=([],[])
    for (cx,cy),(dx,dy),(tx,ty) in (((0,255),(0,1),(1,0)),((295,300),(1,0),(0,1)),((340,595),(0,1),(1,0))):
        # Broad L-shaped route arrow readable at speed and from aerial cameras.
        rx,ry=-dy,dx;half=.42
        _quad(arrows,(cx-4*dx-half*rx,cy-4*dy-half*ry,.024),(cx-4*dx+half*rx,cy-4*dy+half*ry,.024),
              (cx+dx+half*rx,cy+dy+half*ry,.024),(cx+dx-half*rx,cy+dy-half*ry,.024))
        ex,ey=cx+dx+3.3*tx,cy+dy+3.3*ty
        _quad(arrows,(cx+dx-half*dx,cy+dy-half*dy,.024),(cx+dx+half*dx,cy+dy+half*dy,.024),
              (ex+half*dx,ey+half*dy,.024),(ex-half*dx,ey-half*dy,.024))
        start=len(arrows[0]);arrows[0].extend(((ex+2.2*tx,ey+2.2*ty,.024),(ex-1.1*tx+1.7*dx,ey-1.1*ty+1.7*dy,.024),(ex-1.1*tx-1.7*dx,ey-1.1*ty-1.7*dy,.024)));arrows[1].append((start,start+1,start+2))
    _mesh_object("worn white lane markings",*white,mats["white"],collection)
    _mesh_object("double yellow centre markings",*yellow,mats["yellow"],collection)
    _mesh_object("worn intersection crosswalks",*crossing,mats["white"],collection)
    _mesh_object("route turn arrows",*arrows,mats["white"],collection)
    _mesh_object("irregular pavement repair patches",*repairs,mats["patch"],collection)


def _near_turn(x,y,radius=52.0):
    return any(math.hypot(x-tx,y-ty)<radius for tx,ty in TURN_CENTRES)


def _buildings(collection,mats,rng):
    shells,windows,ground,roofs,awnings,signs,roofdetail,tanks,billboards,facade=[([],[]) for _ in range(10)]
    shell_mats=[mats["brick"],mats["concrete"],mats["stone"],mats["dark"]]
    shell_ids,window_ids=[],[]
    xb=(WORLD_X[0],)+X_STREETS+(WORLD_X[1],)
    yb=(WORLD_Y[0],)+Y_STREETS+(WORLD_Y[1],)
    number=0
    for block_x,(x0,x1) in enumerate(zip(xb[:-1],xb[1:])):
        for block_y,(y0,y1) in enumerate(zip(yb[:-1],yb[1:])):
            left,right=x0+22,x1-22;bottom,top=y0+22,y1-22
            if right-left<20 or top-bottom<20:continue
            nx=2 if right-left<160 else 3;ny=2;gap=rng.uniform(4.5,7.5)
            cell_w=(right-left-gap*(nx-1))/nx;cell_d=(top-bottom-gap)/ny
            for ix in range(nx):
                for iy in range(ny):
                    bx0=left+ix*(cell_w+gap);by0=bottom+iy*(cell_d+gap)
                    bw=cell_w-rng.uniform(0,5.5);bd=cell_d-rng.uniform(0,5.5)
                    cx,cy=bx0+bw/2,by0+bd/2
                    if _near_turn(cx,cy):bw=max(12,bw-9);bd=max(12,bd-9)
                    district=(block_x*3+block_y*5+ix+iy)%5
                    height=rng.uniform(*((18,38),(28,62),(45,92),(24,56),(60,126))[district])
                    _box_faces(shells,(cx,cy,height/2),(bw,bd,height));shell_ids.extend([(number+district)%4]*6)
                    _box_faces(roofs,(cx,cy,height+.45),(bw+.18,bd+.18,.9))
                    # Parapets, ducts, air handlers and tanks keep high views
                    # from exposing featureless roof slabs.
                    for sign in (-1,1):
                        _box_faces(roofdetail,(cx+sign*(bw/2-.22),cy,height+1.03),(.30,bd-.45,1.05))
                        _box_faces(roofdetail,(cx,cy+sign*(bd/2-.22),height+1.03),(bw-.45,.30,1.05))
                    for unit in range(3+(number%5)):
                        ux=cx+rng.uniform(-bw*.34,bw*.34);uy=cy+rng.uniform(-bd*.34,bd*.34)
                        _box_faces(roofdetail,(ux,uy,height+1.15),(rng.uniform(1.1,2.8),rng.uniform(.9,2.1),rng.uniform(.7,1.5)))
                        _box_faces(roofdetail,((ux+cx)/2,uy,height+.72),(abs(ux-cx)+.2,.32,.28))
                    if height>42 and number%4==0:
                        _box_faces(tanks,(cx+bw*.18,cy-bd*.14,height+2.3),(2.6,2.6,3.8))
                        for legx in (-1,1):
                            for legy in (-1,1):_box_faces(roofdetail,(cx+bw*.18+legx,cy-bd*.14+legy,height+1),(.15,.15,2))
                    if height<64 and number%6==0:
                        _box_faces(billboards,(cx,cy-bd*.22,height+4.6),(bw*.46,.26,4.8))
                        for leg in (-1,1):_box_faces(roofdetail,(cx+leg*bw*.18,cy-bd*.22,height+2),(.14,.14,3.7))
                    floors=max(3,int((height-5.2)/3.15))
                    for axis in (0,1):
                        span=bd if axis==0 else bw;bays=max(3,int(span/3.1));step=span/bays
                        for sign in (-1,1):
                            for floor in range(floors):
                                z0=5.72+floor*3.15;z1=min(z0+2.15,height-.6)
                                if z1<=z0:continue
                                for bay in range(bays):
                                    a=-span/2+bay*step+.25;b=-span/2+(bay+1)*step-.25
                                    if axis==0:
                                        pos=cx+sign*(bw/2+.012);face=((pos,cy+a,z0),(pos,cy+b,z0),(pos,cy+b,z1),(pos,cy+a,z1))
                                    else:
                                        pos=cy+sign*(bd/2+.012);face=((cx+a,pos,z0),(cx+b,pos,z0),(cx+b,pos,z1),(cx+a,pos,z1))
                                    if sign>0:face=tuple(reversed(face))
                                    _quad(windows,*face);window_ids.append(1 if (number*13+floor*7+bay*3+sign)%47==0 else 0)
                    # Glaze the two faces nearest a road, with one deep awning each.
                    distances=[(abs(cx-x),0,x) for x in X_STREETS]+[(abs(cy-y),1,y) for y in Y_STREETS]
                    for _,axis,road in sorted(distances)[:2]:
                        if axis==0:
                            sign=-1 if road<cx else 1;pos=cx+sign*(bw/2+.025);span=bd
                            face=((pos,cy-span*.42,.45),(pos,cy+span*.42,.45),(pos,cy+span*.42,4.15),(pos,cy-span*.42,4.15))
                            if sign>0:face=tuple(reversed(face))
                            _quad(ground,*face);_box_faces(awnings,(pos+sign*.65,cy,4.28),(1.2,span*.72,.17))
                        else:
                            sign=-1 if road<cy else 1;pos=cy+sign*(bd/2+.025);span=bw
                            face=((cx-span*.42,pos,.45),(cx+span*.42,pos,.45),(cx+span*.42,pos,4.15),(cx-span*.42,pos,4.15))
                            if sign<0:face=tuple(reversed(face))
                            _quad(ground,*face);_box_faces(awnings,(cx,pos+sign*.65,4.28),(span*.72,1.2,.17))
                    nearest_x=min(X_STREETS,key=lambda v:abs(v-cx));xsign=-1 if nearest_x<cx else 1
                    nearest_y=min(Y_STREETS,key=lambda v:abs(v-cy));ysign=-1 if nearest_y<cy else 1
                    if number%2==0:_box_faces(signs,(cx+xsign*(bw/2+.16),cy-bd*.27,5.5),(.22,3.2,.72))
                    if number%3!=1:_box_faces(signs,(cx+bw*.23,cy+ysign*(bd/2+.16),5.25),(3.6,.22,.64))
                    # Piers, lintels, kick plates and side doors break up the
                    # empty shop glass on both street-facing elevations.
                    for offset in (-.34,-.11,.12,.35):
                        _box_faces(facade,(cx+bw*offset,cy+ysign*(bd/2+.08),2.18),(.22,.18,4.25))
                        _box_faces(facade,(cx+xsign*(bw/2+.08),cy+bd*offset,2.18),(.18,.22,4.25))
                    _box_faces(facade,(cx,cy+ysign*(bd/2+.10),4.35),(bw*.86,.20,.22))
                    _box_faces(facade,(cx+xsign*(bw/2+.10),cy,4.35),(.20,bd*.86,.22))
                    _box_faces(facade,(cx,cy+ysign*(bd/2+.12),.72),(bw*.86,.24,.46))
                    number+=1
    _mesh_object("varied architectural building shells",*shells,None,collection,materials=shell_mats,material_ids=shell_ids)
    _mesh_object("office and apartment glazing",*windows,None,collection,materials=[mats["glass"],mats["litglass"]],material_ids=window_ids)
    _mesh_object("ground floor shop glazing",*ground,mats["shopglass"],collection)
    _mesh_object("roof edges and mechanical rooms",*roofs,mats["roof"],collection)
    _mesh_object("muted fabric shop awnings",*awnings,mats["awning"],collection)
    _mesh_object("abstract shop sign boxes",*signs,mats["sign"],collection)
    _mesh_object("rooftop parapets ducts and HVAC",*roofdetail,mats["roof"],collection)
    _mesh_object("rooftop water tanks",*tanks,mats["iron"],collection)
    _mesh_object("roofline billboard panels",*billboards,mats["sign"],collection)
    _mesh_object("shopfront piers lintels and doors",*facade,mats["iron"],collection)


def _street_furniture(collection,mats):
    poles,arms,signals,red,green,bins,benches,planters,foliage=[([],[]) for _ in range(9)]
    def post(accum,x,y,height,width=.09):_box_faces(accum,(x,y,.15+height/2),(width,width,height))
    for x in X_STREETS:
        for y in range(int(WORLD_Y[0])+25,int(WORLD_Y[1])-20,31):
            if any(abs(y-cross)<25 for cross in Y_STREETS):continue
            for side in (-1,1):
                px=x+side*17;post(poles,px,y,7.7,.11);_box_faces(arms,(px-side*.72,y,7.75),(1.4,.09,.09))
                if not _reserved(px,y) and (y//31+side)%3==0:_box_faces(bins,(px,y+2.3,.66),(.55,.55,1.1))
    for y in Y_STREETS:
        for x in range(int(WORLD_X[0])+25,int(WORLD_X[1])-20,31):
            if any(abs(x-cross)<25 for cross in X_STREETS):continue
            for side in (-1,1):
                py=y+side*17;post(poles,x,py,7.7,.11);_box_faces(arms,(x,py-side*.72,7.75),(.09,1.4,.09))
                if not _reserved(x,py) and (x//31+side)%4==0:
                    _box_faces(benches,(x+2.5,py,.62),(1.45,.36,.12));_box_faces(benches,(x+2.5,py+side*.24,1),(1.45,.1,.78))
    for x in X_STREETS:
        for y in Y_STREETS:
            for sx,sy in ((-1,-1),(-1,1),(1,-1),(1,1)):
                px,py=x+sx*17.2,y+sy*17.2;post(poles,px,py,5.2,.13)
                _box_faces(signals,(px-sx*.33,py-sy*.33,4.25),(.54,.54,1.45))
                _box_faces(green if (int(x+y)+sx+sy)%3 else red,(px-sx*.62,py-sy*.62,4.18),(.12,.12,.25))
    for x in X_STREETS:
        for y in range(int(WORLD_Y[0])+45,int(WORLD_Y[1])-40,58):
            if any(abs(y-cross)<28 for cross in Y_STREETS):continue
            side=-1 if (int(y)+int(x))%2 else 1;px=x+side*18.1
            if _reserved(px,y):continue
            _box_faces(planters,(px,y,.46),(1.2,1.45,.72));_box_faces(foliage,(px,y,1.14),(1.44,1.68,.83))
    for name,geom,mat in (("streetlight poles",poles,mats["iron"]),("streetlight arms",arms,mats["iron"]),
        ("traffic signal housings",signals,mats["signal"]),("red signal lenses",red,mats["red"]),
        ("green signal lenses",green,mats["green"]),("sidewalk litter bins",bins,mats["iron"]),
        ("street benches",benches,mats["iron"]),("concrete planter boxes",planters,mats["concrete"]),
        ("dense planter foliage",foliage,mats["leaf"])):_mesh_object(name,*geom,mat,collection)


def _trees(collection,rng):
    tree_path=ASSET_DIR/"tree_small_02_1k.blend"
    if not tree_path.exists():return
    with bpy.data.libraries.load(str(tree_path),link=False) as (_,target):
        target.collections=["tree_small_02_LOD1"]
    prototype=target.collections[0];prototype.name="SY CC0 tree prototype"
    positions=[]
    for x in X_STREETS:
        for y in range(int(WORLD_Y[0])+30,int(WORLD_Y[1])-30,70):
            if not any(abs(y-c)<27 for c in Y_STREETS):
                for side in (-1,1):positions.append((x+side*18.6,y+side*2.1))
    for y in Y_STREETS:
        for x in range(int(WORLD_X[0])+30,int(WORLD_X[1])-30,70):
            if not any(abs(x-c)<27 for c in X_STREETS):
                for side in (-1,1):positions.append((x+side*2.1,y+side*18.6))
    for index,(x,y) in enumerate(positions):
        if _reserved(x,y,2):continue
        inst=bpy.data.objects.new(f"street tree {index:03d}",None);inst.instance_type="COLLECTION";inst.instance_collection=prototype
        inst.location=(x+rng.uniform(-.6,.6),y+rng.uniform(-1.4,1.4),.18)
        scale=rng.uniform(2.15,3.25);inst.scale=(scale*rng.uniform(.9,1.07),scale*rng.uniform(.9,1.07),scale)
        inst.rotation_euler.z=rng.uniform(-math.pi,math.pi);collection.objects.link(inst)


def _parked_and_people(collection,mats,rng):
    bodies,cabins,glass,tyres,people,heads,legs=[([],[]) for _ in range(7)]
    car_mats=[mats["silver"],mats["redcar"],mats["navy"],mats["whitecar"]];car_ids=[]
    def route_v(x,y):return abs(x)<18 and -135<y<319 or abs(x-340)<18 and 281<y<659
    def route_h(x,y):return abs(y-300)<18 and -19<x<359 or abs(y-640)<18 and 321<x<849
    allow_route=os.environ.get("SWITCHYARD_ROUTE_PARKING","1")!="0"
    def safe_route_v(x,y):
        return allow_route and ((x==0 and -100<y<205) or (x==340 and 375<y<548))
    def safe_route_h(x,y):
        return allow_route and ((y==300 and 70<x<255) or
                                (y==640 and (410<x<595 or 730<x<815)))
    slots=[]
    for x in X_STREETS:
        for y in range(int(WORLD_Y[0])+42,int(WORLD_Y[1])-35,22):
            if any(abs(y-cross)<37 for cross in Y_STREETS):continue
            for side in (-1,1):
                if not route_v(x,y) or (safe_route_v(x,y) and (y//22+side)%4==0):
                    slots.append((x+side*12.7,y,0))
    for y in Y_STREETS:
        for x in range(int(WORLD_X[0])+42,int(WORLD_X[1])-35,22):
            if any(abs(x-cross)<37 for cross in X_STREETS):continue
            for side in (-1,1):
                if not route_h(x,y) or (safe_route_h(x,y) and (x//22+side)%4==0):
                    slots.append((x,y+side*12.7,1))
    for index,(x,y,axis) in enumerate(slots):
        if index%3==1 or _reserved(x,y,3):continue
        length=rng.uniform(4.15,5.05);width=rng.uniform(1.72,1.93);sx,sy=(width,length) if axis==0 else (length,width)
        _box_faces(bodies,(x,y,.53),(sx,sy,.64));car_ids.extend([index%4]*6);_box_faces(cabins,(x,y,1.04),(sx*.82,sy*.53,.54))
        if axis==0:
            _box_faces(glass,(x-width*.42,y,1.07),(.025,length*.42,.33))
            for wx in (-width*.53,width*.53):
                for wy in (-length*.31,length*.31):_box_faces(tyres,(x+wx,y+wy,.34),(.15,.58,.58))
        else:
            _box_faces(glass,(x,y-width*.42,1.07),(length*.42,.025,.33))
            for wx in (-length*.31,length*.31):
                for wy in (-width*.53,width*.53):_box_faces(tyres,(x+wx,y+wy,.34),(.58,.15,.58))
    for x in X_STREETS:
        for y in range(int(WORLD_Y[0])+36,int(WORLD_Y[1])-35,43):
            if any(abs(y-c)<36 for c in Y_STREETS):continue
            side=-1 if (y//43)%2 else 1;px=x+side*rng.uniform(17.7,20)
            if _reserved(px,y,8):continue
            scale=rng.uniform(.92,1.08);_box_faces(people,(px,y,.85*scale),(.38,.27,.92*scale));_box_faces(heads,(px,y,1.54*scale),(.27,.25,.29))
            for dx in (-.1,.1):_box_faces(legs,(px+dx,y,.30),(.12,.13,.60))
    # Car arrays above intentionally remain unlinked. Production uses the same
    # positions from parked_car_placements() with the licensed sedan asset.
    _mesh_object("distant sidewalk people",*people,mats["cloth"],collection)
    _mesh_object("distant pedestrian heads",*heads,mats["skin"],collection);_mesh_object("distant pedestrian legs",*legs,mats["dark"],collection)


def parked_car_placements():
    """Return safe transforms for fleet.make sedan instances."""
    allow_route=os.environ.get("SWITCHYARD_ROUTE_PARKING","1")!="0"
    stride=max(2,int(os.environ.get("SWITCHYARD_PARKING_STRIDE","4")));slots=[]
    def route_v(x,y):return abs(x)<18 and -135<y<319 or abs(x-340)<18 and 281<y<659
    def route_h(x,y):return abs(y-300)<18 and -19<x<359 or abs(y-640)<18 and 321<x<849
    def safe_v(x,y):return allow_route and ((x==0 and -100<y<205) or (x==340 and 375<y<548))
    def safe_h(x,y):return allow_route and ((y==300 and 70<x<255) or (y==640 and (410<x<595 or 730<x<815)))
    for x in X_STREETS:
        for y in range(int(WORLD_Y[0])+42,int(WORLD_Y[1])-35,22):
            if any(abs(y-cross)<37 for cross in Y_STREETS):continue
            for side in (-1,1):
                if not route_v(x,y) or (safe_v(x,y) and (y//22+side)%4==0):slots.append((x+side*12.7,y,0))
    for y in Y_STREETS:
        for x in range(int(WORLD_X[0])+42,int(WORLD_X[1])-35,22):
            if any(abs(x-cross)<37 for cross in X_STREETS):continue
            for side in (-1,1):
                if not route_h(x,y) or (safe_h(x,y) and (x//22+side)%4==0):slots.append((x,y+side*12.7,1))
    result=[]
    for index,(x,y,axis) in enumerate(slots):
        if index%stride or _reserved(x,y,3):continue
        result.append({"name":f"parked-{index:03d}","location":[x,y,.18],
                       "yaw":(math.pi if index%2 else 0) if axis==0 else (math.pi/2 if index%2 else -math.pi/2),
                       "paint_index":index%6})
    return result


def _overhead_utilities(collection,mats):
    wires=([],[])
    for y in (0.,150.,470.):
        for x0,x1 in zip(X_STREETS[:-1],X_STREETS[1:]):
            if y==0 and x0<170:continue
            for offset in (-.10,.10):_quad(wires,(x0+23,y+offset,10.6),(x1-23,y+offset,10.6),(x1-23,y+offset+.035,10.55),(x0+23,y+offset+.035,10.55))
    for x in (170.,510.,680.):
        for y0,y1 in zip(Y_STREETS[:-1],Y_STREETS[1:]):
            for offset in (-.10,.10):_quad(wires,(x+offset,y0+23,10.6),(x+offset,y1-23,10.6),(x+offset+.035,y1-23,10.55),(x+offset+.035,y0+23,10.55))
    _mesh_object("secondary street utility wires",*wires,mats["iron"],collection)


def build():
    previous=bpy.data.collections.get(COLLECTION_NAME)
    if previous:
        for obj in list(previous.objects):bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.collections.remove(previous)
    collection=bpy.data.collections.new(COLLECTION_NAME);bpy.context.scene.collection.children.link(collection)
    rng=random.Random(2026121704);mats=_materials()
    _road_grid(collection,mats,rng);_buildings(collection,mats,rng);_street_furniture(collection,mats)
    _trees(collection,rng);_parked_and_people(collection,mats,rng);_overhead_utilities(collection,mats)
    collection["coordinate_system"]="X east, Y north, Z up, road Z=0"
    collection["x_streets"]=",".join(str(v) for v in X_STREETS);collection["y_streets"]=",".join(str(v) for v in Y_STREETS)
    collection["road_half_width_m"]=ROAD_HALF_WIDTH;collection["building_front_offset_m"]=BLOCK_INSET
    collection["route_polyline"]="0,-120;0,300;340,300;340,640;830,640"
    collection["reserved_zones"]=";".join(",".join(str(v) for v in zone) for zone in RESERVED_ZONES)
    collection["static_props_only"]=True


if __name__=="__main__":build()
