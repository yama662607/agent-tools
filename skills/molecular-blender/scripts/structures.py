# /// script
# requires-python = ">=3.11"
# dependencies = ["gemmi==0.7.5", "numpy", "scipy", "scikit-image", "PeptideBuilder==1.1.0"]
# ///
"""Find, acquire, inspect, and prepare structural coordinates for Blender."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlencode

import gemmi


def show(value):
    print(json.dumps(value, ensure_ascii=False, indent=2))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def get(url, dest=None):
    args = ["curl", "-fsSL", "--retry", "2", "--max-time", "90"]
    if dest:
        subprocess.run([*args, "-o", str(dest), url], check=True)
    else:
        return json.loads(subprocess.check_output([*args, url]))


@contextmanager
def bundle(out):
    out = Path(out)
    if out.exists():
        raise ValueError(
            f"Output already exists: {out}. Inspect it or choose a new path."
        )
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "bundle"
        stage.mkdir()
        yield stage
        stage.rename(out)
    print(out.resolve())


def record(folder, **values):
    values["recorded_utc"] = datetime.now(UTC).isoformat()
    (folder / "source.json").write_text(
        json.dumps(values, ensure_ascii=False, indent=2) + "\n"
    )


def structure(path):
    st = gemmi.read_structure(str(path))
    if not len(st) or not st[0].count_atom_sites():
        raise ValueError("No atomic coordinates found.")
    st.setup_entities()
    return st


def polymers(chain):
    return [
        res
        for res in chain.first_conformer()
        if res.entity_type == gemmi.EntityType.Polymer
    ]


def summary(st):
    chains = []
    for chain in st[0]:
        residues = polymers(chain)
        if residues:
            chains.append(
                {
                    "auth_chain": chain.name,
                    "first": str(residues[0].seqid),
                    "last": str(residues[-1].seqid),
                    "observed_residues": len(residues),
                    "label_chains": sorted({r.subchain for r in residues}),
                }
            )
    return {
        "title": dict(st.info).get("_struct.title", ""),
        "method": dict(st.info).get("_exptl.method", ""),
        "resolution_angstrom": st.resolution or None,
        "models": [m.num for m in st],
        "first_model_polymer_chains": chains,
    }


def search(args):
    query = (
        "uniprot_accession:" + args.accession.upper() if args.accession else args.text
    )
    params = {
        "q": query,
        "fq": "{!collapse field=pdb_id}",
        "rows": args.limit,
        "wt": "json",
        "fl": "pdb_id,title,experimental_method,resolution",
    }
    show(
        get("https://www.ebi.ac.uk/pdbe/search/pdb/select?" + urlencode(params))[
            "response"
        ]
    )


def fetch_pdb(args):
    entry = args.id.upper()
    if not re.fullmatch(r"[0-9][A-Z0-9]{3}|PDB_[A-Z0-9]{8}", entry):
        raise ValueError("Expected a PDB accession.")
    suffix = f"-assembly{args.assembly}" if args.assembly else ""
    url = f"https://files.rcsb.org/download/{entry}{suffix}.cif"
    with bundle(args.out) as dest:
        path = dest / "model.cif"
        get(url, path)
        st = structure(path)
        file_id = dict(st.info).get("_entry.id", "").upper()
        # RCSB assembly exports can carry the placeholder XXXX in _entry.id.
        if file_id != entry and not (args.assembly and file_id == "XXXX"):
            raise ValueError("Downloaded entry ID differs from requested entry.")
        record(
            dest,
            source="PDB",
            entry=entry,
            assembly=args.assembly or "deposited",
            url=url,
            file_entry_id=file_id,
            sha256=digest(path),
            **summary(st),
        )


def afdb(args):
    acc = args.accession.upper()
    if not re.fullmatch(r"[A-Z0-9]+(?:-[0-9]+)?", acc):
        raise ValueError("Expected a UniProt accession.")
    url = f"https://alphafold.ebi.ac.uk/api/prediction/{acc}"
    models = get(url)
    fields = (
        "entryId",
        "uniprotAccession",
        "uniprotStart",
        "uniprotEnd",
        "latestVersion",
        "cifUrl",
        "paeDocUrl",
    )
    if not args.out:
        show([{key: row.get(key) for key in fields} for row in models])
        return
    rows = [
        r
        for r in models
        if (
            r["entryId"] == args.model_id
            if args.model_id
            else r["uniprotAccession"] == acc
        )
    ]
    if len(rows) != 1:
        raise ValueError("Select one listed entry with --model-id.")
    row = rows[0]
    with bundle(args.out) as dest:
        coords = dest / "model.cif"
        get(row["cifUrl"], coords)
        st = structure(coords)
        pae_hash = None
        if row.get("paeDocUrl"):
            pae = dest / "pae.json"
            get(row["paeDocUrl"], pae)
            json.loads(pae.read_text())
            pae_hash = digest(pae)
        record(
            dest,
            source="AlphaFold DB prediction",
            api=url,
            model_metadata=row,
            sha256=digest(coords),
            pae_sha256=pae_hash,
            **summary(st),
        )


def peptide(args):
    import PeptideBuilder
    from Bio.PDB import PDBIO

    seq = args.sequence.upper()
    if not re.fullmatch(r"[ACDEFGHIKLMNPQRSTVWY]{2,}", seq):
        raise ValueError(
            "Provide two or more standard amino acids in one-letter notation."
        )
    phi, psi = (-120.0, 140.0) if args.pose == "extended" else (-57.0, -47.0)
    model = PeptideBuilder.make_structure(
        seq, [phi] * (len(seq) - 1), [psi] * (len(seq) - 1)
    )
    with bundle(args.out) as dest:
        path = dest / "model.pdb"
        io = PDBIO()
        io.set_structure(model)
        io.save(str(path))
        record(
            dest,
            source="ideal peptide geometry",
            tool="PeptideBuilder 1.1.0",
            sequence=seq,
            phi_deg=phi,
            psi_deg=psi,
            sha256=digest(path),
            **summary(structure(path)),
        )


def predict(args):
    exe = shutil.which("colabfold_batch")
    if not exe:
        raise ValueError(
            "colabfold_batch is required. Run predict in the configured ColabFold environment."
        )
    if args.alignment.suffix.lower() != ".a3m" or not args.alignment.is_file():
        raise ValueError("Expected an existing ColabFold-compatible .a3m alignment.")
    with bundle(args.out) as dest:
        shutil.copyfile(args.alignment, dest / "query.a3m")
        command = [exe, "query.a3m", "results", "--model-type", args.model_type]
        subprocess.run(command, cwd=dest, check=True)
        results = dest / "results"
        top = sorted(results.glob("*unrelaxed_rank_001*.pdb"))
        scores = sorted(results.glob("*scores_rank_001*.json"))
        if len(top) != 1 or len(scores) != 1:
            raise ValueError(
                "Expected one rank-001 PDB and scores file for the input alignment."
            )
        info = summary(structure(top[0]))
        json.loads(scores[0].read_text())
        record(
            dest,
            source="ColabFold prediction",
            command=command,
            input_sha256=digest(dest / "query.a3m"),
            ranked_coordinates=str(top[0].relative_to(dest)),
            sha256=digest(top[0]),
            scores=str(scores[0].relative_to(dest)),
            **info,
        )


def surface(args):
    import numpy as np
    from envelope import surface_nm

    st = structure(args.file)
    model = next((m for m in st if m.num == args.model), None)
    if model is None:
        raise ValueError(
            f"Model {args.model} missing. Available: {[m.num for m in st]}"
        )
    xyz = []
    used = []
    for chain in model:
        if chain.name != args.chain:
            continue
        for res in polymers(chain):
            if (
                args.residues
                and not args.residues[0] <= res.seqid.num <= args.residues[1]
            ):
                continue
            atoms = [
                a
                for a in res.first_conformer()
                if not a.element.is_hydrogen and a.occ > 0
            ]
            if atoms:
                used.append(str(res.seqid))
                xyz.extend([a.pos.x, a.pos.y, a.pos.z] for a in atoms)
    if not xyz:
        raise ValueError(
            "No polymer heavy atoms in selection. Check author chain and residue IDs."
        )
    verts, faces = surface_nm(np.asarray(xyz) * 0.1)
    source = Path(args.file).resolve()
    checksum = digest(source)
    provenance = None
    manifests = [source.parent / "source.json"]
    if source.parent.name == "results":
        manifests.append(source.parents[1] / "source.json")
    for manifest in manifests:
        if manifest.is_file():
            candidate = json.loads(manifest.read_text())
            if candidate.get("sha256") == checksum:
                provenance = candidate
                break
    with bundle(args.out) as dest:
        path = dest / "surface.npz"
        np.savez_compressed(path, v=verts.astype("float32"), f=faces)
        record(
            dest,
            source_file=source.name,
            source_sha256=checksum,
            coordinate_provenance=provenance,
            model=args.model,
            auth_chain=args.chain,
            author_residues=used,
            atoms=len(xyz),
            frame="source coordinates",
            unit="nm",
            extent_nm=np.ptp(verts, axis=0).tolist(),
            kernel="Gaussian heavy-atom envelope, voxel 0.085 nm, sigma 1.7 voxels, level 0.018",
            sha256=digest(path),
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    subs = p.add_subparsers(dest="cmd", required=True)
    q = subs.add_parser(
        "search", help="Search PDBe entries by text or exact UniProt accession"
    )
    group = q.add_mutually_exclusive_group(required=True)
    group.add_argument("--accession")
    group.add_argument("--text")
    q.add_argument("--limit", type=int, default=10)
    q.set_defaults(run=search)
    q = subs.add_parser(
        "pdb", help="Fetch deposited coordinates or one biological assembly"
    )
    q.add_argument("id")
    q.add_argument("out")
    q.add_argument("--assembly", type=int)
    q.set_defaults(run=fetch_pdb)
    q = subs.add_parser(
        "afdb", help="List predictions, or download coordinates and available PAE"
    )
    q.add_argument("accession")
    q.add_argument("out", nargs="?")
    q.add_argument("--model-id")
    q.set_defaults(run=afdb)
    q = subs.add_parser("inspect", help="Summarize PDB or mmCIF coordinates")
    q.add_argument("file", type=Path)
    q.set_defaults(
        run=lambda a: show(dict(sha256=digest(a.file), **summary(structure(a.file))))
    )
    q = subs.add_parser("peptide", help="Build an idealized peptide conformer")
    q.add_argument("sequence")
    q.add_argument("out")
    q.add_argument("--pose", choices=["extended", "helix"], required=True)
    q.set_defaults(run=peptide)
    q = subs.add_parser(
        "predict", help="Run an installed ColabFold on one local alignment"
    )
    q.add_argument("alignment", type=Path)
    q.add_argument("out")
    q.add_argument(
        "--model-type",
        required=True,
        choices=["alphafold2_ptm", "alphafold2_multimer_v3"],
    )
    q.set_defaults(run=predict)
    q = subs.add_parser(
        "surface", help="Build a nanometre NPZ mesh from one author chain"
    )
    q.add_argument("file")
    q.add_argument("out")
    q.add_argument("--chain", required=True)
    q.add_argument("--model", type=int, default=1)
    q.add_argument("--residues", nargs=2, type=int, metavar=("FIRST", "LAST"))
    q.set_defaults(run=surface)
    args = p.parse_args()
    try:
        args.run(args)
    except (ValueError, RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        p.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
