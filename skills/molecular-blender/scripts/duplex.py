"""Create an idealized, adjustable dsDNA asset along local +X. Run in Blender."""
from math import cos, sin, tau, radians
from pathlib import Path
import os

# Use the same studio, materials and export conventions as the structural assets.
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import asset, bpy, collection, material, save, studio, tube

bp=int(os.getenv("DNA_BP","42"))
if bp<2:
    raise ValueError("DNA_BP must be at least 2")
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.name=f"Duplex • {bp} bp"
c=collection(f"B-DNA • {bp} bp • idealized")
strand=[material("Strand A • iris",(.27,.13,.56)),material("Strand B • orchid",(.65,.20,.46))]
pairs=material("Base pairs • pale gold",(.86,.57,.27))
def xyz(i,shift):
    angle=tau*i/10.5+shift
    return (.34*i,.90*cos(angle),.90*sin(angle))
for shift,mat in zip((0,radians(140)),strand):
    tube(c,mat.name,[xyz(i/8,shift) for i in range((bp-1)*8+1)],.115,mat)
for i in range(bp):
    tube(c,f"Base pair {i+1:03d}",[xyz(i,0),xyz(i,radians(140))],.075,pairs)
length=.34*(bp-1)
c['rise_nm']=.34
c['bp_per_turn']=10.5
c['base_pairs']=bp
asset(c,"Ideal B-DNA. End origin, local +X axis. Sequence-independent; schematic grooves.")
studio(max(length*1.16,6),(length/2,0,0),(.22,-1,.40),False)
save('Duplex-'+str(bp)+'bp')
