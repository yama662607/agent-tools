# /// script
# dependencies = ["numpy", "scipy", "scikit-image"]
# ///
"""Build nanometre molecular envelopes in the coordinate frame of the 3J8Y lattice."""

from pathlib import Path
import os
import json
import numpy as np
from envelope import surface_nm
from scipy.spatial import cKDTree

here = Path(os.getenv("MOLECULE_DATA", Path.cwd()))
coords = here / "coordinates"
surfaces = here / "motor-surfaces"
surfaces.mkdir(exist_ok=True)
axis_z = 35.0
origin = np.array([0, 0, axis_z])
report = {"axis_nm": axis_z, "nominal_gap_nm": axis_z - 12.5}


def atoms(path, chain, first, last):
    rows = [
        r
        for r in path.read_text().splitlines()
        if r.startswith("ATOM")
        and r[21] == chain
        and first <= int(r[22:26]) <= last
        and r[16] in (" ", "A")
        and r[76:78].strip() != "H"
    ]
    ids = [(int(r[22:26]), r[12:16].strip()) for r in rows]
    xyz = np.array([[float(r[i : i + 8]) * 0.1 for i in (30, 38, 46)] for r in rows])
    return ids, xyz


def unit(a):
    return a / np.linalg.norm(a)


def basis(axis, roll):
    u = unit(axis)
    v = unit(roll - u * (u @ roll))
    return np.array([u, v, np.cross(u, v)])


def envelope(name, xyz):
    verts, faces = surface_nm(xyz)
    np.savez_compressed(surfaces / (name + ".npz"), v=verts.astype("float32"), f=faces)
    report[name] = {
        "extent_xyz_nm": np.ptp(verts, axis=0).round(3).tolist(),
        "center_nm": xyz.mean(0).round(3).tolist(),
        "atoms": len(xyz),
    }


reference = coords / "3J8Y.pdb"


def lattice_frame(points):
    return points[:, [2, 0, 1]] * [1, -1, -1] + [4.86, -5.10, 0.07]


# Keep each head attached to the tubulin it was solved against. For 9L7M
# the motor-contacting alpha/beta pair is C/B, across adjacent deposited units.
reference_parts = [atoms(reference, c, 1, 500) for c in "AB"]
neighbor_atoms = []
central = np.vstack([lattice_frame(points) for _, points in reference_parts])
for pf in range(13):
    angle = 2 * np.pi * pf / 13
    cs, sn = np.cos(angle), np.sin(angle)
    rot_pf = np.array([[1, 0, 0], [0, cs, sn], [0, -sn, cs]])
    stagger = (-1.5 * 8.2 * pf / 13 + 4.1) % 8.2 - 4.1
    for j in range(-2, 5):
        neighbor_atoms.append(central @ rot_pf + [8.2 * j + stagger, 0, axis_z])
wall = cKDTree(np.vstack(neighbor_atoms))
head_ends = []
head_atoms = []
for pdb, name, site, bind_chains in [
    ("4HNA", "rear", 0.0, "AB"),
    ("9L7M", "front", 8.2, "CB"),
]:
    path = coords / (pdb + ".pdb")
    ids, xyz = atoms(path, "K", 1, 337)
    mobile, target = [], []
    for chain, (ref_ids, ref_xyz) in zip(bind_chains, reference_parts):
        keys, pts = atoms(path, chain, 1, 500)
        a, b = dict(zip(keys, pts)), dict(zip(ref_ids, lattice_frame(ref_xyz) + origin))
        common = [k for k in a if k in b and k[1] == "CA" and 10 <= k[0] < 420]
        mobile.extend(a[k] for k in common)
        target.extend(b[k] for k in common)
    mobile, target = np.array(mobile), np.array(target)
    u, _, vt = np.linalg.svd((mobile - mobile.mean(0)).T @ (target - target.mean(0)))
    rot = u @ np.diag([1, 1, np.linalg.det(u @ vt)]) @ vt

    def fitted(x):
        return (x - mobile.mean(0)) @ rot + target.mean(0) + [site, 0, 0]

    rigid_head = fitted(xyz)
    # Move the whole head minimally away from the wall if alternative side-chain
    # conformations conflict after transferring between the two tubulin structures.
    for dz in np.arange(0, 0.401, 0.01):
        delta = np.array([0, 0, -dz])
        head = rigid_head + delta
        distances = wall.query(head)[0]
        if distances.min() >= 0.23:
            break
    assert distances.min() >= 0.23 and sum(distances < 0.45) >= 20
    envelope(name, head)
    head_atoms.append(head)
    ca = dict(zip(ids, xyz))
    end = fitted(ca[max(k for k in ca if k[1] == "CA")]) + delta
    head_ends.append(end)
    residual = fitted(mobile) - target - [site, 0, 0]
    report[name].update(
        tubulin_fit_rmsd_nm=float(np.sqrt(np.mean(np.sum(residual**2, axis=1)))),
        radial_clearance_adjustment_nm=float(dz),
        minimum_tubulin_distance_nm=float(distances.min()),
        head_atoms_within_045_nm=int(sum(distances < 0.45)),
        last_ca_nm=end.tolist(),
    )

# Use one rigid rotation for the two stalk chains together, preserving their
# interchain packing and the bend in the published model. Only the pose is chosen.
chains = [atoms(coords / "9PMB.pdb", c, 338, 560) for c in "AB"]
ca = [dict(zip(keys, points)) for keys, points in chains]


def mid(i):
    return np.mean([x[i, "CA"] for x in ca], axis=0)


root = mid(338)
axis = mid(560) - root
source_basis = basis(axis, mid(372) - root)
# The deposited rear head includes its docked linker to 337. Start stalk A there,
# and pick a side-on pose with the coiled coil extending towards the anchor.
rear, front = head_ends
direction = unit(np.array([0.82, 0.49, -0.29]))
head_tree = cKDTree(np.vstack(head_atoms))
backbone = np.array([x[i, "CA"] for x in ca for i in range(342, 561)])
best = None
for angle in np.linspace(-np.pi, np.pi, 721):
    dest = basis(direction, np.array([0.0, np.cos(angle), np.sin(angle)]))
    rot = source_basis.T @ dest
    joint = rear + np.array([0.18, 0.00, -0.33])

    def position(p):
        return (p - ca[0][338, "CA"]) @ rot + joint

    front_link = np.linalg.norm(position(ca[1][338, "CA"]) - front)
    near = [position(x[i, "CA"]) for x in ca for i in range(340, 561, 2)]
    r = np.array(near)
    # Favor an accessible front linker, a wall-clear stalk and an exposed tag.
    clearance = np.sqrt(r[:, 1] ** 2 + (r[:, 2] - axis_z) ** 2).min()
    head_clearance = head_tree.query(position(backbone))[0].min()
    end_z = position(ca[0][560, "CA"])[2]
    cost = (
        1000 * max(0, 0.53 - head_clearance) ** 2
        + 20 * max(0, front_link - 4.7) ** 2
        + 20 * max(0, 13.9 - clearance) ** 2
        + (end_z - 13.1) ** 2
        + 0.1 * front_link
    )
    if best is None or cost < best[0]:
        best = cost, rot.copy(), joint.copy()
_, rot, joint = best


def position(p):
    return (p - ca[0][338, "CA"]) @ rot + joint


for i, (keys, points) in enumerate(chains):
    envelope("stalk-" + "AB"[i], position(points))
report["stalk_N"] = [position(x[338, "CA"]).tolist() for x in ca]
report["stalk_C"] = [position(x[560, "CA"]).tolist() for x in ca]
report["front_link_nm"] = float(np.linalg.norm(front - position(ca[1][338, "CA"])))
report["minimum_head_to_stalk_CA_nm_from_342"] = float(
    head_tree.query(position(backbone))[0].min()
)
report["glass_tag_z_nm"] = report["stalk_C"][0][2]
(surfaces / "placement.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=1))
