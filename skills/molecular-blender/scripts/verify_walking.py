"""Check the saved walking animation in glass and lattice coordinates."""

import bpy
import numpy as np
from mathutils import Vector

s = bpy.context.scene
assert s["unit"] == "nm" and not bpy.data.libraries
assert s.render.fps == 24 and s.frame_end == 216
R = float(s["spacing_nm"])
mt = s.objects["Track • minus-end leading"]
col = [bpy.data.collections[f"Motor {i} • fixed on glass"] for i in (1, 2, 3)]
# Compare the meshes actually assigned to animated objects against the prepared
# structural surfaces. This catches a stale template even if its motion is valid.
import os
from pathlib import Path

surfaces = Path(os.getenv("MOLECULE_DATA", Path.cwd())) / "motor-surfaces"


def check_mesh(mesh, name):
    with np.load(surfaces / (name + ".npz")) as reference:
        xyz = np.empty((len(mesh.vertices), 3), dtype=np.float32)
        mesh.vertices.foreach_get("co", xyz.ravel())
        np.testing.assert_allclose(xyz, reference["v"], rtol=0, atol=1e-5)


for i, group in enumerate(col, start=1):
    for k in "AB":
        head = group.objects[f"Motor {i} head {k}"]
        check_mesh(head.data, "front")
        stalk = next(
            o for o in group.objects if o.name.startswith(f"Neck and stalk {k} • 9PMB")
        )
        check_mesh(stalk.data, "stalk-" + k)
    assert any(o.name.startswith("AviTag A") for o in group.objects)

fixed = {}
bound_hist = {}
max_link = 0
min_radius = 100.0
stalk_verts = {}
for i, group in enumerate(col, start=1):
    for o in group.objects:
        if o.name.startswith("Neck and stalk"):
            xyz = np.zeros(len(o.data.vertices) * 3, dtype=np.float32)
            o.data.vertices.foreach_get("co", xyz)
            stalk_verts[o.name] = xyz.reshape(-1, 3)
for f in range(1, 217):
    s.frame_set(f)
    assert abs(mt.location.x + (f - 1) * R / 24) < 2e-5
    for i, group in enumerate(col, start=1):
        anchor = s.objects[f"Fixed anchor {i}"]
        pivot = s.objects[f"Pivot {i}"]
        coords = (np.asarray(anchor.matrix_world).copy(), np.array(pivot.location))
        if f == 1:
            fixed[i] = coords
        assert all(np.allclose(a, b, atol=1e-5) for a, b in zip(fixed[i], coords))
        bound = 0
        for k in "AB":
            h = s.objects[f"Motor {i} head {k}"]
            on_wall = abs(h.location.z) < 1e-5 and abs(h.location.y) < 1e-5
            index = (h.location.x + R - mt.location.x) / R
            if on_wall:
                bound += 1
                assert abs(index - round(index)) < 2e-5
                hist = bound_hist.setdefault((i, k), [])
                if not hist or hist[-1] != round(index):
                    hist.append(round(index))
            link = group.objects[f"Flexible neck {i}{k}"]
            pts = [Vector(p.co[:3]) for p in link.data.splines[0].points]
            max_link = max(max_link, sum((a - b).length for a, b in zip(pts, pts[1:])))
        assert bound >= 1, (i, f)
        for o in group.objects:
            if o.name not in stalk_verts:
                continue
            matrix = np.asarray(o.matrix_world)
            assert np.allclose(matrix[:3, :3].T @ matrix[:3, :3], np.eye(3), atol=1e-5)
            yz = stalk_verts[o.name] @ matrix[1:3, :3].T + matrix[1:3, 3] - [0, 35]
            min_radius = min(min_radius, float(np.sqrt((yz * yz).sum(axis=1)).min()))
for steps in bound_hist.values():
    assert len(steps) >= 4 and all(b - a == 2 for a, b in zip(steps, steps[1:]))
assert max_link < 14 * 0.38
assert min_radius > 13.41  # Maximum radial extent of the rendered 3J8Y lattice.
print(
    "PASS: all 216 frames; 3 fixed anchors; at least one bound head per motor; successive binding sites for each head advance 2 x 8.2 nm. Max neck contour",
    round(max_link, 3),
    "nm. Closest stalk surface to track axis",
    round(min_radius, 3),
    "nm.",
)
