"""Build-time integrity checks for the city grid."""
import sys
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from street import BLOCK_INSET,COLLECTION_NAME,ROAD_HALF_WIDTH,ROUTE,X_STREETS,Y_STREETS,build
build();collection=bpy.data.collections[COLLECTION_NAME]
assert collection["road_half_width_m"]==14.0 and collection["building_front_offset_m"]==19.0
assert tuple(float(v) for v in collection["x_streets"].split(","))==X_STREETS
assert tuple(float(v) for v in collection["y_streets"].split(","))==Y_STREETS
for name in ("connected wet street grid","continuous raised sidewalk blocks","varied architectural building shells","office and apartment glazing","traffic signal housings","rooftop parapets ducts and HVAC","secondary street utility wires"):
    assert bpy.data.objects.get(name) is not None,name
assert len(collection.objects)<250,len(collection.objects)
meshes=[obj for obj in collection.objects if obj.type=="MESH"]
vertices=sum(len(obj.data.vertices) for obj in meshes);polygons=sum(len(obj.data.polygons) for obj in meshes)
assert vertices>45_000,vertices;assert polygons>15_000,polygons
print({"objects":len(collection.objects),"meshes":len(meshes),"vertices":vertices,"polygons":polygons,"route":ROUTE})
