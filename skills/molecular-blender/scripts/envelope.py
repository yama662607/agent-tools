"""Gaussian heavy-atom envelope used by the kinesin scenes. Input and output in nm."""

import numpy as np
from scipy.ndimage import gaussian_filter
from skimage.measure import marching_cubes


def surface_nm(xyz):
    spacing = 0.085
    corner = xyz.min(0) - 0.75
    voxels = np.rint((xyz - corner) / spacing).astype(int)
    shape = voxels.max(0) + 11
    if np.prod(shape, dtype=object) > 100_000_000:
        raise ValueError(
            "Surface grid is too large. Select a smaller chain or residue range."
        )
    grid = np.zeros(shape, dtype=np.float32)
    np.add.at(grid, tuple(voxels.T), 1)
    verts, faces, _, _ = marching_cubes(gaussian_filter(grid, 1.7), level=0.018)
    return verts * spacing + corner, faces[:, ::-1]
