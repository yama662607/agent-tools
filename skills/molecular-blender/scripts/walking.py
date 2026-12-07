"""Animate three motors with experimental KIF5B head and two-chain stalk meshes."""

import json
import math
import bpy
from mathutils import Quaternion, Vector
from build import HERE, aim, lattice, object_in, save, tube
from motor_parts import (
    camera,
    ease,
    fresh,
    ground_and_light,
    keycam,
    make_mt,
    motor,
    shader,
    bind_handles,
    collection,
)

period = 8.2
fps = 24
frames = 216


def copy_to(src, group, name):
    o = src.copy()
    o.name = name
    group.objects.link(o)
    return o


def record(obj, path, f):
    obj.keyframe_insert(data_path=path, frame=f)


def phase(i, t):
    # One lattice step per display second. Each motor has a different clock;
    # modest bounded timing fluctuations keep the average speed matched.
    delay = [0.02, 0.34, 0.67][i]
    return t + delay + 0.045 * math.sin(2 * math.pi * t / (3.4 + i * 0.45) + 0.8 * i)


def swing(fraction):
    p = min(1, max(0, (fraction - 0.09) / 0.82))
    return ease(p), math.sin(math.pi * p) ** 2


def glide():
    placement = HERE / "motor-surfaces/placement.json"
    if not placement.exists():
        raise FileNotFoundError(
            "Run uv run scripts/surfaces.py with MOLECULE_DATA set before building the structural motor."
        )
    spec = json.loads(placement.read_text())
    s = fresh("Three surface-bound kinesins", "nm", frames)
    parts = motor(spec)
    origin = Vector((0, 0, 0))
    axis = Vector((1, 0, 0))
    vertical = Vector((0, 0, 1))
    N = [Vector(v) for v in spec["stalk_N"]]
    base = Vector(spec["stalk_C"][0])
    joint = (N[0] + N[1]) / 2
    connector = Vector(spec["front"]["last_ca_nm"]) - axis * period
    colors = [
        shader("Head A • copper", (0.92, 0.27, 0.043), 0.39),
        shader("Head B • ivory gold", (1, 0.73, 0.24), 0.4),
    ]
    ground_and_light(s)
    lamp = bpy.data.lights.new("Under-wall reflection", "AREA")
    lamp.shape = "DISK"
    lamp.energy, lamp.size = 36000, 85
    light = object_in(s.collection, lamp.name, lamp)
    light.location = (0, -83, 13)
    aim(light, (0, 0, 20))
    mt = make_mt(s, lattice(), "Track • minus-end leading")
    mt.location.z = spec["axis_nm"]
    bind_handles(s, mt, 90, 170)
    head_mesh = parts.objects["Front head • 9L7M K"].data
    stalk_sources = [
        parts.objects["Neck and stalk " + c + " • 9PMB 338–560"] for c in "AB"
    ]
    foot_sources = [
        ob
        for ob in parts.objects
        if ob.name.startswith(("Glass-side biotin pocket", "AviTag A", "Biotin–lysine"))
    ]
    assert len(foot_sources) == 3
    free_tag = next(ob for ob in parts.objects if ob.name.startswith("Partner AviTag"))

    motors = []
    for i, (site, yaw_angle) in enumerate([(-6, 0.55), (0, 0.9), (6, 1.63)]):
        group = collection("Motor %d • fixed on glass" % (i + 1))
        yaw = Quaternion(vertical, yaw_angle)
        # Allow different glass attachment positions while heads use the same track.
        shift = axis * (site + phase(i, 0)) * period
        fixed = joint + shift + yaw @ (base - joint)
        anchor = object_in(group, "Fixed anchor %d" % (i + 1))
        anchor.location = fixed - yaw @ base
        anchor.rotation_mode = "QUATERNION"
        anchor.rotation_quaternion = yaw
        for src in foot_sources:
            o = copy_to(src, group, src.name + " / " + str(i + 1))
            o.parent = anchor
        stalk = object_in(group, "Pivot %d" % (i + 1))
        stalk.rotation_mode = "QUATERNION"
        for src in [*stalk_sources, free_tag]:
            o = copy_to(src, group, src.name + " / " + str(i + 1))
            o.parent = stalk
            o.location -= base
        stalk.location = fixed
        heads = []
        links = []
        for k in range(2):
            h = object_in(group, "Motor %d head %s" % (i + 1, "AB"[k]), head_mesh)
            h.material_slots[0].link = "OBJECT"
            h.material_slots[0].material = colors[k]
            heads.append(h)
            link = tube(
                group,
                "Flexible neck %d%s" % (i + 1, "AB"[k]),
                [(0, 0, 0)] * 7,
                0.19,
                colors[k],
            )
            links.append(link)
        motors.append((site, yaw, fixed, stalk, heads, links))
    cam = camera(s)
    max_link = 0
    min_head_distance = 100
    movement = Vector((0, -3.85, -3.95))
    for f in range(1, frames + 1):
        t = (f - 1) / fps
        mt.location.x = -period * t
        record(mt, "location", f)
        for i, (site, yaw, fixed, stalk, heads, links) in enumerate(motors):
            q = phase(i, t)
            step = math.floor(q)
            frac = q - step
            advance, lift = swing(frac)
            ca = []
            for k, h in enumerate(heads):
                moving = k == step % 2
                lattice_index = site + step + (2 * advance if moving else 1)
                delta = axis * (lattice_index * period + mt.location.x) + (
                    movement * lift if moving else origin
                )
                # The front template sits on site 1 in the source frame.
                h.location = delta - axis * period
                record(h, "location", f)
                ca.append(connector + delta)
            desired = (ca[0] + ca[1]) / 2 + Vector((-0.20, -0.30, -1.40))
            rot = (yaw @ (joint - base)).rotation_difference(desired - fixed) @ yaw
            rot = rot @ Quaternion(
                (joint - base).normalized(), math.radians((60, 52, 65)[i])
            )
            stalk.rotation_quaternion = rot
            record(stalk, "rotation_quaternion", f)
            min_head_distance = min(min_head_distance, (ca[0] - ca[1]).length)
            for k, link in enumerate(links):
                end = fixed + rot @ (N[k] - base)
                pts = []
                for j, p in enumerate(link.data.splines[0].points):
                    u = j / 6
                    point = ca[k].lerp(end, u) + Vector((0, 0.04, -0.15)) * math.sin(
                        math.pi * u
                    )
                    pts.append(point)
                    p.co = (*point, 1)
                    record(p, "co", f)
                max_link = max(
                    max_link, sum((a - b).length for a, b in zip(pts, pts[1:]))
                )
        zoom = ease((t - 3.6) / 1.8)
        target = (7 + 1.0 * zoom, 0, 22 - 5.6 * zoom)
        span = 146 * (61 / 146) ** zoom
        keycam(
            cam, f, target, (0.06 + 0.09 * zoom, -1, 0.095 - 0.048 * zoom), span, 170
        )
        s.frame_set(f)
    print(
        "RIG MEASUREMENTS: longest displayed neck",
        max_link,
        "minimum equal-core center separation",
        min_head_distance,
        flush=True,
    )
    assert max_link < 14 * 0.38, max_link
    s["visible_neck_contour_max_nm"] = max_link
    s["spacing_nm"] = period
    s["display_seconds_per_step"] = 1.0
    s["motor_count"] = 3
    s["illustrative_motion"] = (
        "Same 9L7M core for both heads. Sliding glass-frame trajectory, swing and stalk pivots are illustrative."
    )
    s.render.resolution_x, s.render.resolution_y = 1600, 900
    s.cycles.samples = 16
    # Keep the named fixed close-up for stills and custom cuts.
    close = camera(s)
    close.name = "Motor contact"
    keycam(close, 1, (8, 0, 16.4), (0.15, -1, 0.047), 61, 170)
    s.camera = cam
    s["model_sources"] = (
        "Heads: 9L7M K; stalk: 9PMB A/B 338–560; lattice: 3J8Y A/B; static rear head: 4HNA K."
    )
    s.frame_set(1)
    save("Gliding")
