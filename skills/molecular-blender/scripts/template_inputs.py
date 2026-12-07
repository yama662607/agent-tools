"""Retrieve missing public PDB templates in the versions of the assembly used for the figure."""

import gzip
from pathlib import Path
import subprocess
import tempfile


def fetch_inputs(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for entry in ("3J8Y", "1BNA", "4HNA", "9L7M", "9PMB", "2AVI", "4F5S"):
        assembly = entry in ("2AVI", "4F5S")
        path = folder / (f"{entry}-assembly1.pdb" if assembly else f"{entry}.pdb")
        if path.is_file():
            continue
        suffix = ".pdb1.gz" if assembly else ".pdb"
        url = f"https://files.rcsb.org/download/{entry}{suffix}"
        data = subprocess.check_output(
            ["curl", "-fsSL", "--retry", "2", "--max-time", "90", url]
        )
        if assembly:
            data = gzip.decompress(data)
        if b"\nATOM  " not in data:
            raise ValueError(f"No ATOM records in {url}")
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as tmp:
            tmp.write(data)
        Path(tmp.name).replace(path)
