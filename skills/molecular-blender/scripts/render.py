"""blender -b FILE.blend -P render.py -- OUTPUT [--width 2560] [--frames]"""
from pathlib import Path
import argparse
import sys
import bpy

args=argparse.ArgumentParser()
args.add_argument("output",type=Path)
args.add_argument("--width",default=2560,type=int)
args.add_argument("--samples",default=48,type=int)
args.add_argument("--metal",action="store_true",help="Use Metal on a Mac with compiled Cycles kernels")
args.add_argument("--frames",action="store_true")
args.add_argument("--transparent",action="store_true",help="Hide substrate and render RGBA")
args.add_argument("--frame",type=int)
args.add_argument("--camera",help="Select a named camera, e.g. Motor contact")
a=args.parse_args(sys.argv[sys.argv.index("--")+1:])
scene=bpy.context.scene
if a.metal:
    prefs=bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type='METAL'
    prefs.refresh_devices()
    if not any(d.type=='METAL' for d in prefs.devices):
        raise RuntimeError("Metal GPU not found. Run without --metal to render on CPU.")
    for device in prefs.devices:
        device.use=device.type=='METAL'
    scene.cycles.device='GPU'
scene.render.resolution_x=a.width
scene.render.resolution_y=round(a.width*9/16)
scene.cycles.samples=a.samples
if a.transparent:
    scene.render.film_transparent=True
    for o in scene.objects:
        if o.name.startswith(("Substrate •", "Lower glass •")): o.hide_render=True
if a.camera: scene.camera=scene.objects[a.camera]
if a.frame: scene.frame_set(a.frame)
out=a.output.resolve()
out.parent.mkdir(parents=True,exist_ok=True)
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGBA'
scene.render.filepath=str(out)
bpy.ops.render.render(animation=a.frames,write_still=not a.frames)
