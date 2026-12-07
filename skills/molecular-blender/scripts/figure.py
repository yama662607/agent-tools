"""Prepare an editable figure using the asset created with the public skill."""

import argparse
import math
import sys
from pathlib import Path
import bpy
from mathutils import Matrix, Vector

p = argparse.ArgumentParser(
    description="Frame a single nanometre asset and render a transparent figure."
)
p.add_argument("output", type=Path, help="New .blend file; the PNG uses the same stem")
p.add_argument("--bar-nm", type=float, required=True)
p.add_argument("--width", type=int, default=1440)
p.add_argument("--height", type=int, default=1200)
args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
output = args.output.resolve()
if (
    output.suffix.lower() != ".blend"
    or output.exists()
    or output.with_suffix(".png").exists()
):
    p.error("Choose new .blend and .png output paths.")
if (
    not math.isfinite(args.bar_nm)
    or args.bar_nm <= 0
    or min(args.width, args.height) < 64
):
    p.error("Use a positive finite scale bar and at least 64 pixels per axis.")
scene = bpy.context.scene
objects = [o for o in scene.objects if o.type == "MESH"]
if len(objects) != 1 or scene.get("unit") != "nm":
    p.error("Open a single nm asset saved by structure_asset.py.")
head = objects[0]
corners = [head.matrix_world @ Vector(c) for c in head.bound_box]
lo = Vector([min(v[i] for v in corners) for i in range(3)])
hi = Vector([max(v[i] for v in corners) for i in range(3)])
center = (lo + hi) / 2
aspect = args.width / args.height
width = max(1.16 * (hi.z - lo.z), 1.28 * args.bar_nm, (hi.y - lo.y) * aspect / 0.72)
height = width / aspect
size = max(width, height, hi.x - lo.x)
right = Vector((0, 0, 1))
up = Vector((0, 1, 0))
back = right.cross(up)
orientation = Matrix((right, up, back)).transposed().to_quaternion()
target = center - up * (height * 0.09)


def locate(x, y, z):
    return target + x * right + y * up + z * back


def link(obj):
    scene.collection.objects.link(obj)
    return obj


def area(name, x, y, z, power, light_size):
    unit = size / 8.4
    lamp = bpy.data.lights.new(name, "AREA")
    lamp.energy = power * (size / 8.4) ** 2
    lamp.shape = "DISK"
    lamp.size = light_size * unit
    obj = link(bpy.data.objects.new(name, lamp))
    obj.location = center + unit * (x * right + y * up + z * back)
    obj.rotation_euler = (center - obj.location).to_track_quat("-Z", "Y").to_euler()


mat = head.data.materials[0]
mat.diffuse_color = (0.025, 0.33, 0.42, 1)
mat.use_nodes = True
shader = mat.node_tree.nodes.get("Principled BSDF")
shader.inputs["Base Color"].default_value = mat.diffuse_color
shader.inputs["Roughness"].default_value = 0.51
head["figure_axes"] = "horizontal +Z, vertical +Y, view from -X; 1 BU = 1 nm"
cam = link(
    bpy.data.objects.new(
        "Orthographic camera", bpy.data.cameras.new("Orthographic camera")
    )
)
cam.location = locate(0, 0, size * 2.5)
cam.rotation_euler = orientation.to_euler()
cam.data.type = "ORTHO"
cam.data.ortho_scale = width
cam.data.clip_start = size * 0.001
cam.data.clip_end = size * 10
cam.data.sensor_fit = "HORIZONTAL"
scene.camera = cam
area("Key | upper left", -4.5, 6, 7, 825, 5)
area("Fill | lower right", 4, -2, 6, 235, 5)
area("Rim | upper right", 3, 5, -3, 590, 4)
scene.world = bpy.data.worlds.new("Soft ambient studio")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.17

ink = bpy.data.materials.new("Scale | dark slate")
ink.use_nodes = True
nodes = ink.node_tree.nodes
nodes.remove(nodes.get("Principled BSDF"))
emission = nodes.new("ShaderNodeEmission")
emission.inputs[0].default_value = (0.018, 0.035, 0.048, 1)
ink.node_tree.links.new(
    emission.outputs[0], nodes.get("Material Output").inputs["Surface"]
)
label_text = f"{args.bar_nm:g} nm"
half = args.bar_nm / 2
thickness = 0.004 * height
mesh = bpy.data.meshes.new(label_text)
mesh.from_pydata(
    [
        (-half, -thickness, 0),
        (half, -thickness, 0),
        (half, thickness, 0),
        (-half, thickness, 0),
    ],
    [],
    [(0, 1, 2, 3)],
)
bar = link(bpy.data.objects.new(f"Scale bar | {label_text}", mesh))
bar.location = locate(0, -0.34 * height, 0)
bar.rotation_euler = orientation.to_euler()
mesh.materials.append(ink)
font = bpy.data.curves.new("Scale label", "FONT")
font.body = label_text
font.align_x = "CENTER"
font.align_y = "CENTER"
font.size = 0.052 * min(width, height)
font.materials.append(ink)
label = link(bpy.data.objects.new(f"Label | {label_text}", font))
label.rotation_euler = orientation.to_euler()
label.location = locate(0, -0.418 * height, 0)
scene.render.engine = "CYCLES"
scene.cycles.samples = 24
scene.cycles.use_denoising = True
scene.render.resolution_x = args.width
scene.render.resolution_y = args.height
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.film_transparent = True
scene.render.filepath = "//" + output.with_suffix(".png").name
bpy.context.view_layer.objects.active = head
head.select_set(True)
for screen in bpy.data.screens:
    for area_view in screen.areas:
        if area_view.type == "VIEW_3D":
            space = area_view.spaces.active
            space.region_3d.view_perspective = "CAMERA"
            space.region_3d.view_location = center
            space.region_3d.view_distance = size
            space.overlay.show_overlays = False
bpy.context.preferences.filepaths.save_version = 0
output.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(output), relative_remap=False)
bpy.ops.render.render(write_still=True)
