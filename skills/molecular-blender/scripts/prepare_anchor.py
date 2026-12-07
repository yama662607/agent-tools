# /// script
# dependencies = ["numpy", "scipy", "scikit-image"]
# ///
"""Build nm envelopes of the BSA and avidin scaffold and locate a bound biotin."""

from pathlib import Path
import os
import numpy as np
from scipy.ndimage import gaussian_filter
from skimage.measure import marching_cubes

root = Path(os.getenv("MOLECULE_DATA", Path.cwd())) / "coordinates"
for pdb in ("4F5S", "2AVI"):
    atoms = []
    ligand = []
    model = 1
    for l in (root / f"{pdb}-assembly1.pdb").read_text().splitlines():
        if l.startswith("MODEL"):
            model = int(l.split()[1])
        if l.startswith(("ATOM  ", "HETATM")):
            p = [float(l[i : i + 8]) * 0.1 for i in (30, 38, 46)]
            if l.startswith("ATOM  ") and l[16] in (" ", "A"):
                atoms.append(p)
            if l[17:20] == "BTN" and model == 1 and l[21] == "A":
                ligand.append((l[12:16].strip(), p))
    points = np.asarray(atoms)
    center = points.mean(axis=0)
    points -= center
    if ligand:
        axis = np.asarray(dict(ligand)["C11"]) - center
        z = axis / np.linalg.norm(axis)
        y = np.cross(z, [1, 0, 0])
        y /= np.linalg.norm(y)
        basis = np.stack([np.cross(y, z), y, z]).T
    else:
        _, _, axes = np.linalg.svd(points, full_matrices=False)
        basis = axes.T
        if np.linalg.det(basis) < 0:
            basis[:, -1] *= -1
    points = points @ basis
    origin = points.min(axis=0) - 0.7
    vox = np.rint((points - origin) / 0.11).astype(int)
    grid = np.zeros(vox.max(axis=0) + 8, np.float32)
    np.add.at(grid, tuple(vox.T), 1)
    field = gaussian_filter(grid, 1.55)
    v, f, _, _ = marching_cubes(field, 0.024)
    v = v * 0.11 + origin
    bottom = v[:, 2].min()
    v[:, 2] -= bottom
    lig = (np.asarray([p for _, p in ligand]).reshape(-1, 3) - center) @ basis
    lig[:, 2] -= bottom
    np.savez_compressed(root / f"{pdb}.npz", v=v, f=f[:, ::-1], lig=lig)
    print(pdb, v.max(0) - v.min(0))
