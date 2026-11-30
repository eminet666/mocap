"""Export BVH retraité (logique pure, sans Tkinter).

Écrit squelette, offsets et mouvement tels qu'ils sont dans data (doigts retirés,
fps changé, lissage, repère, noms...). Le fichier est relisible par importers/bvh_parser.py.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from exporters.table import ExportOptions
from model import MocapData


def _fmt(vec, decimals: int) -> str:
    return " ".join(f"{v:.{decimals}f}" for v in np.round(np.array(vec, float), decimals) + 0.0)


def _end_offset(joint) -> tuple:
    """End Site d'un joint terminal. S'il n'en a pas (ex. main sans doigts) : la moitié de son OFFSET."""
    if joint.end_offset is not None:
        return joint.end_offset
    return tuple(0.5 * v for v in joint.offset)


def _write_joint(lines: list, data: MocapData, kids: dict, i: int, depth: int, d: int) -> None:
    """Ajoute à lines le bloc ROOT/JOINT du joint i, ses enfants et son End Site éventuel."""
    j, tab = data.joints[i], "\t" * depth
    kind = "ROOT" if j.parent < 0 else "JOINT"
    lines += [f"{tab}{kind} {j.name}", f"{tab}{{",
              f"{tab}\tOFFSET {_fmt(j.offset, d)}",
              f"{tab}\tCHANNELS {len(j.channels)} {' '.join(j.channels)}".rstrip()]
    for k in kids[i]:
        _write_joint(lines, data, kids, k, depth + 1, d)
    if not kids[i]:
        lines += [f"{tab}\tEnd Site", f"{tab}\t{{",
                  f"{tab}\t\tOFFSET {_fmt(_end_offset(j), d)}", f"{tab}\t}}"]
    lines.append(f"{tab}}}")


def write_bvh(data: MocapData, path, opts: ExportOptions | None = None) -> list:
    """Écrit un fichier .bvh. Seul opts.decimals est utilisé. Renvoie les fichiers écrits."""
    opts = opts or ExportOptions()
    d = opts.decimals
    if not 0 <= d <= 12:
        raise ValueError("Le nombre de décimales doit être compris entre 0 et 12")
    if data.n_frames < 1:
        raise ValueError("Aucune frame à exporter")
    bad = [j.name for j in data.joints if not j.name or any(c.isspace() for c in j.name)]
    if bad:
        raise ValueError(f"Noms de joints invalides pour un BVH (espaces) : {', '.join(bad)}")

    kids = {i: [] for i in range(len(data.joints))}
    for i, j in enumerate(data.joints):
        if j.parent >= 0:
            kids[j.parent].append(i)

    lines = ["HIERARCHY"]
    _write_joint(lines, data, kids, 0, 0, d)
    lines += ["MOTION", f"Frames: {data.n_frames}", f"Frame Time: {data.frame_time:.6f}"]
    motion = np.round(data.motion, d) + 0.0
    lines += [" ".join(f"{v:.{d}f}" for v in row) for row in motion]

    path = Path(path).with_suffix(".bvh")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return [path]
