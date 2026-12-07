"""Assemble a same-scale illustrative bridge from two saved asset libraries."""
from pathlib import Path
import sys
import os
from math import pi
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import OUT, bpy, collection, material, object_in, save, studio, tube

catalog=Path(os.getenv("MOLECULE_LIBRARY", OUT))
def load_asset(file, name):
    with bpy.data.libraries.load(str(catalog/file),link=False) as (source,dest):
        if name not in source.collections:
            raise ValueError(f"{name} missing from {file}")
        dest.collections=[name]
    return dest.collections[0]

def place(parts,asset,name,xyz):
    o=object_in(parts,name)
    o.instance_type='COLLECTION'
    o.instance_collection=asset
    o.empty_display_size=.4
    o.location=xyz
    return o

bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.name="Interfilament bridge • illustrative geometry"
filament=load_asset("Gliding.blend","Microtubule • 13 protofilaments")
motor=load_asset("Gliding.blend","Kinesin • anchored pair")
bp=int(os.getenv("DNA_BP","42"))
duplex=load_asset(f"Duplex-{bp}bp.blend",f"B-DNA • {bp} bp • idealized")
length=(bp-1)*duplex["rise_nm"]
spacing=length+28
parts=collection("Assembly • local nanometre scale")
height = motor.get("axis_height_nm", 32.0)
for sign in (-1,1):
    y=sign*spacing/2
    place(parts,filament,"Microtubule", (0,y,height))
    for x in (-24.6,0,24.6):
        # Source motor origin is its foot. Read actual anchor offset from the collection.
        place(parts,motor,"Surface-bound motor",Vector((x,y,0)) + motor.instance_offset)
bpy.context.view_layer.update()
deps=bpy.context.evaluated_depsgraph_get()
hits=[]
for sign in (-1,1):
    ok,pt,*_=scene.ray_cast(deps,Vector((2,0,height)),Vector((0,sign,0)))
    if not ok: raise ValueError("No tubulin surface in bridge direction")
    hits.append(pt.copy())
gap=hits[1].y-hits[0].y
if gap<length: raise ValueError("Duplex is longer than the available gap")
start_y=(hits[0].y+hits[1].y-length)/2
link=place(parts,duplex,"DNA bridge",(2,start_y,height))
link.rotation_euler.z=pi/2
# Illustrative terminal links join the end of a backbone to the facing surface.
connector=material("Terminal attachment • schematic",(.56,.29,.49))
from math import cos, sin, tau
for idx,hit in zip((0,bp-1),hits):
    angle=tau*idx/10.5
    end=(2-.9*cos(angle),start_y+.34*idx,height+.9*sin(angle))
    tube(parts,"Terminal attachment",[end,hit],.18,connector)
scene["Scope"]="Illustrative single-duplex connection. Terminal chemistry and binding sites unspecified."
scene["Facing surfaces at bridge axis (nm)"]=gap
studio(max(spacing+46,90),(2,0,30),(.15,-.48,1))
save("DNA-bridge")
print(f"Facing surface separation {gap:.2f} nm, duplex end-centre separation {length:.2f} nm")
