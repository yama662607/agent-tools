"""Blender geometry and lighting for the structure-based motor reconstruction."""

import math
import random
import bpy
import numpy as np
from mathutils import Vector
from build import (
    HERE,
    COUNT,
    REPEAT,
    aim,
    material,
    object_in,
    asset,
    collection,
    face_mesh,
    tube,
)

rng = random.Random(81)
FPS = 24


def fresh(name, unit, frames):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.name = name
    s["unit"] = unit
    s.render.engine = "CYCLES"
    s.cycles.samples = 16
    s.cycles.use_denoising = True
    s.render.fps = FPS
    s.render.resolution_x, s.render.resolution_y = 1920, 1080
    s.render.resolution_percentage = 100
    s.frame_end = frames
    s.world = bpy.data.worlds.new("Diffuse aquatic fill")
    s.world.color = (0.15, 0.22, 0.29)
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    return s


def block(name, loc, dim, mat, bevel=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.name = name
    for v in o.data.vertices:
        for i in range(3):
            v.co[i] *= dim[i]
    o.data.materials.append(mat)
    if bevel:
        m = o.modifiers.new("Polished edge", "BEVEL")
        m.width = bevel
        m.segments = 5
        o.modifiers.new("Surface normals", "WEIGHTED_NORMAL")
    return o


def shader(name, rgb, rough=0.4, metal=0, trans=0, ior=1.45):
    m = material(name, rgb)
    bs = m.node_tree.nodes["Principled BSDF"]
    for k, v in [
        ("Roughness", rough),
        ("Metallic", metal),
        ("Transmission Weight", trans),
        ("IOR", ior),
    ]:
        bs.inputs[k].default_value = v
    return m


def camera(s):
    c = object_in(
        s.collection,
        "Film camera",
        bpy.data.cameras.new("Orthographic, calibrated field width"),
    )
    c.data.type = "ORTHO"
    c.data.clip_start = 0.0002
    c.data.clip_end = 50000
    s.camera = c
    return c


def keycam(c, f, target, vec, span, dist):
    c.location = Vector(target) + Vector(vec).normalized() * dist
    aim(c, target)
    c.data.ortho_scale = span
    for prop in ("location", "rotation_euler"):
        c.keyframe_insert(data_path=prop, frame=f)
    c.data.keyframe_insert(data_path="ortho_scale", frame=f)


def lighting(s, target, span):
    for name, delta, power, size, col in [
        ("Window", (-0.3, -0.8, 1.1), 13, 0.9, (0.82, 0.95, 1)),
        ("Rim", (0.15, 0.65, 0.68), 17, 0.56, (0.57, 0.85, 1)),
        ("Gold bounce", (0.8, -0.35, 0.33), 6, 0.44, (1, 0.76, 0.53)),
    ]:
        l = bpy.data.lights.new(name, "AREA")
        l.shape = "DISK"
        l.energy = power * span * span
        l.size = span * size
        l.color = col
        o = object_in(s.collection, name, l)
        o.location = Vector(target) + Vector(delta) * span
        aim(o, target)


def base(s, span):
    return block(
        "Lower glass • liquid-side interface",
        (0, 0, -span * 0.2),
        (span * 8, span * 8, span * 0.4),
        shader("Submerged glass", (0.039, 0.092, 0.116), 0.37, 0.27),
    )


def ease(t):
    t = min(1, max(0, t))
    return t * t * (3 - 2 * t)


def instance(c, group, name, loc):
    o = object_in(c, name)
    o.instance_type = "COLLECTION"
    o.instance_collection = group
    o.location = loc
    o.empty_display_size = 0.4
    return o


def set_mesh(name, npz, mat):
    mesh = face_mesh(name, npz["v"], npz["f"], mat)
    mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), bool))
    return mesh


def make_mt(s, group, name):
    root = object_in(s.collection, name)
    root.empty_display_size = 1
    # The same 13-dimer section is instanced without duplicating vertex buffers.
    for j in range(-2, 3):
        o = instance(
            s.collection, group, "3J8Y lattice window", (j * COUNT * REPEAT, 0, 0)
        )
        o.parent = root
    proxy = shader(name + " distant continuation", (0.055, 0.36, 0.42), 0.37)
    for sign in (-1, 1):
        o = tube(
            s.collection,
            "Continuation to physical end",
            [(sign * (2.5 * COUNT * REPEAT - 1), 0, 0), (sign * 2650, 0, 0)],
            12.5,
            proxy,
        )
        o.parent = root
    root["contour_length_nm"] = 5300
    return root


def ground_and_light(s):
    base(s, 180)
    lighting(s, (0, 0, 25), 115)


def bind_handles(s, root, n, xrange):
    mat = shader("Surface DNA • raspberry", (0.84, 0.25, 0.48), 0.35)
    hi = shader("Surface DNA • pale violet", (0.57, 0.36, 0.83), 0.4)
    # Trace the actual height of the exposed mesh instead of starting handles in the lumen.
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    for i in range(n):
        x = rng.uniform(-xrange, xrange)
        theta = rng.uniform(-1.38, 1.38) if i % 3 else rng.uniform(-2.45, 2.45)
        direction = Vector((0, math.sin(theta), math.cos(theta)))
        start = root.location + Vector((x, 0, 0)) + direction * 20
        ok, p, *_ = s.ray_cast(deps, start, -direction, distance=13)
        if not ok:
            continue
        origin = p - root.location
        tangent = Vector((0, math.cos(theta), -math.sin(theta)))
        angle = rng.random() * 6.28
        points = [
            origin
            + direction * (4.4 * t)
            + tangent * (1.1 * math.sin(4 * t + angle) - 1.1 * math.sin(angle))
            + Vector((1.25 * math.sin(t * 3.2), 0, 0))
            for t in np.linspace(0, 1, 13)
        ]
        o = tube(
            s.collection,
            "Grafted DNA • selected handle",
            points,
            0.23,
            mat if i % 3 else hi,
        )
        o.parent = root


def anchor():
    grp = collection("C-terminal AviTag • anchored KIF5C(1–560) interface", False)
    base_mat = shader("Surface albumin", (0.12, 0.27, 0.30), 0.48)
    avid_mat = shader("Avidin-family core", (0.18, 0.42, 0.60), 0.39)
    biotin = shader("Bound biotin", (0.78, 0.70, 0.27), 0.32)
    albumin = np.load(HERE / "coordinates/4F5S.npz")
    avidin = np.load(HERE / "coordinates/2AVI.npz")
    ob = object_in(grp, "Albumin • 4F5S", set_mesh("4F5S surface", albumin, base_mat))
    ob.location.z = -0.16
    prot = object_in(
        grp,
        "NeutrAvidin • avidin core proxy 2AVI",
        set_mesh("2AVI surface", avidin, avid_mat),
    )
    prot.location.z = 5.2
    # Biotin C11 at the exposed end of the crystallographic ligand.
    ligand = avidin["lig"] + np.array([0.0, 0.0, prot.location.z])
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.145)
    sphere = bpy.context.object
    sphere.data.materials.append(biotin)
    bpy.context.scene.collection.objects.unlink(sphere)
    grp.objects.link(sphere)
    sphere.name = "Biotin • heavy atoms"
    sphere.location = ligand[0]
    for pos in ligand[1:]:
        ob = object_in(grp, "Biotin", sphere.data)
        ob.location = pos
    return grp


def curved(grp, name, pts, radius, mat):
    obj = tube(grp, name, pts, radius, mat)
    obj.data.use_fill_caps = True
    return obj


def motor(spec):
    data = HERE / "motor-surfaces"
    foot = np.array(spec["stalk_C"][0]) * [1, 1, 0]
    motor = collection("Kinesin • anchored pair", False)
    a = shader("Heavy chain A • amber", (0.90, 0.37, 0.082), 0.41)
    b = shader("Heavy chain B • honey", (0.98, 0.62, 0.20), 0.40)
    for key, name, material in [
        ("rear", "Rear head • 4HNA K", a),
        ("front", "Front head • 9L7M K", b),
        ("stalk-A", "Neck and stalk A • 9PMB 338–560", a),
        ("stalk-B", "Neck and stalk B • 9PMB 338–560", b),
    ]:
        mesh = set_mesh(name, np.load(data / (key + ".npz")), material)
        ob = object_in(motor, name, mesh)
        ob["units"] = "nm, rigid fit"
        mesh["source"] = name
    # Connect the resolved end of each head to its own neck chain.
    for i, key in enumerate(["rear", "front"]):
        start = np.array(spec[key]["last_ca_nm"])
        end = np.array(spec["stalk_N"][i])
        points = [
            start * (1 - t) + end * t + np.array([0, -0.26, -0.23]) * np.sin(np.pi * t)
            for t in np.linspace(0, 1, 18)
        ]
        curved(
            motor,
            "Neck linker • reconstructed" if i else "Peptide junction",
            points,
            0.19,
            b if i else a,
        )
    anchor_group = anchor()
    anchor_group.name = "Glass-side albumin, avidin-family core and biotin"
    instance(motor, anchor_group, "Glass-side biotin pocket", foot)
    tag = shader("AviTag • bound chain", (0.84, 0.20, 0.38), 0.42)
    free = shader("AviTag • partner chain", (0.68, 0.29, 0.38), 0.44)
    site = foot + np.array(
        [0, 0, 5.2 + np.load(HERE / "coordinates/2AVI.npz")["lig"][0, 2]]
    )
    lys = site + [-0.45, -0.18, 0.64]
    start = np.array(spec["stalk_C"][0])
    pts = [
        start * (1 - t) + lys * t + [0.33 * np.sin(t * 6), 0.22 * np.sin(t * 4), 0]
        for t in np.linspace(0, 1, 22)
    ]
    pts[-1] = lys
    curved(
        motor,
        "AviTag A • peptide backbone and free C terminus",
        [
            *pts,
            lys + [-0.30, -0.25, 0.18],
            lys + [-0.57, -0.51, 0.48],
            lys + [-0.94, -0.48, 0.43],
            lys + [-1.22, -0.72, 0.70],
        ],
        0.18,
        tag,
    )
    curved(
        motor,
        "Biotin–lysine side-chain attachment",
        [lys, lys + [0.16, 0.04, -0.21], site + [0.03, -0.06, 0.16], site],
        0.14,
        tag,
    )
    start = np.array(spec["stalk_C"][1])
    pts = [
        start
        + [
            1.05 * t + 0.54 * np.sin(t * 5),
            1.6 * t + 0.36 * np.sin(t * 5.4),
            -2.55 * t + 0.42 * np.sin(t * 7),
        ]
        for t in np.linspace(0, 1, 28)
    ]
    curved(motor, "Partner AviTag • representative free conformation", pts, 0.18, free)
    motor.instance_offset = foot
    asset(
        motor,
        "KIF5C(1–560) assay model from homologous KIF5B coordinates. One bound tag. Origin on glass, 1 unit = 1 nm.",
    )
    motor["axis_height_nm"] = spec["axis_nm"]
    return motor
