# /// script
# dependencies = ["numpy", "scipy", "scikit-image"]
# ///
"""Make smoothed heavy-atom envelopes in nm. Run with uv run surfaces.py."""
import os
import subprocess
import sys
from pathlib import Path
from collections import defaultdict
import numpy as np
from scipy.ndimage import gaussian_filter
from skimage.measure import marching_cubes

root = Path(os.getenv("MOLECULE_DATA", Path.cwd()))
from template_inputs import fetch_inputs

fetch_inputs(root / "coordinates")
chains = defaultdict(list)
for row in (root / "coordinates/3J8Y.pdb").read_text().splitlines():
    if row.startswith("ATOM"):
        x, y, z = [float(row[i:i+8]) / 10 for i in (30, 38, 46)]
        # Right-handed rigid transform. +X runs from alpha to beta.
        chains[row[21]].append((z + 4.86, -(x + 5.10), -(y - 10.52) - 10.45))

out = root / "envelopes"
out.mkdir(exist_ok=True)
for chain in ("A", "B"):
    points = chains[chain]
    xyz = np.array(points)
    spacing = 0.10
    origin = xyz.min(axis=0) - 0.65
    voxels = np.rint((xyz-origin)/spacing).astype(int)
    grid = np.zeros(voxels.max(axis=0)+8, dtype=np.float32)
    np.add.at(grid, tuple(voxels.T), 1)
    field = gaussian_filter(grid, sigma=1.7)
    vertices, faces, _, _ = marching_cubes(field, level=0.018)
    # marching_cubes descent faces face into the high-density interior.
    np.savez_compressed(out / f"{chain}.npz", v=vertices * spacing + origin, f=faces[:, ::-1])

for script in ("prepare_motor.py", "prepare_anchor.py"):
    subprocess.run([sys.executable, str(Path(__file__).with_name(script))], check=True)
