"""Save a surface bundle as a reusable Blender object asset, at 1 BU per nm."""

import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("surface_bundle", type=Path)
p.add_argument("blend", type=Path)
p.add_argument("--name", required=True)
args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
if args.blend.exists():
    p.error(f"Output already exists: {args.blend}")
meta = json.loads((args.surface_bundle / "source.json").read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
mat = bpy.data.materials.new(args.name)
with np.load(args.surface_bundle / "surface.npz") as data:
    mesh = bpy.data.meshes.new(args.name)
    mesh.from_pydata(data["v"], [], data["f"])
    mesh.update()
    mesh.materials.append(mat)
    mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), dtype=bool))
obj = bpy.data.objects.new(args.name, mesh)
bpy.context.scene.collection.objects.link(obj)
obj.asset_mark()
obj.asset_data.description = f"1 BU = 1 nm | {args.name} | chain {meta['auth_chain']}"
obj["source_metadata"] = json.dumps(meta, ensure_ascii=False)
bpy.context.scene["unit"] = "nm"
args.blend.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(args.blend.resolve()))
