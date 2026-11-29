"""Import BVH : fichier texte -> MocapData (sans Tkinter)."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from model import Joint, MocapData


def _parse_hierarchy(tokens: list) -> list:
    """Lit la section HIERARCHY (jetons séparés par espaces) -> liste de Joint."""
    joints: list = []
    stack: list = []        # joints ouverts ; -2 = bloc "End Site"
    pending = -1
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if t in ("ROOT", "JOINT"):
            joints.append(Joint(tokens[i + 1], stack[-1] if stack else -1))
            pending = len(joints) - 1
            i += 2
        elif t == "End":                                # "End Site"
            pending = -2
            i += 2
        elif t == "{":
            stack.append(pending)
            i += 1
        elif t == "}":
            stack.pop()
            i += 1
        elif t == "OFFSET":
            xyz = tuple(float(v) for v in tokens[i + 1:i + 4])
            if stack[-1] == -2:
                joints[stack[-2]].end_offset = xyz
            else:
                joints[stack[-1]].offset = xyz
            i += 4
        elif t == "CHANNELS":
            n = int(tokens[i + 1])
            joints[stack[-1]].channels = tokens[i + 2:i + 2 + n]
            i += 2 + n
        else:
            i += 1
    return joints


def _parse_motion_header(lines: list, i: int):
    """Lit 'Frames:' et 'Frame Time:' -> (frames déclarées, frame_time, index 1re frame)."""
    declared = 0
    while i < len(lines):
        ln = lines[i].strip().lower()
        if ln.startswith("frames:"):
            declared = int(ln.split(":")[1])
        elif ln.startswith("frame time:"):
            return declared, float(ln.split(":")[1]), i + 1
        i += 1
    raise ValueError("BVH invalide : 'Frame Time' introuvable")


def load_bvh(path) -> MocapData:
    """Charge un fichier .bvh. Aucune conversion : valeurs brutes du fichier."""
    path = Path(path)
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    try:
        m = next(i for i, ln in enumerate(lines) if ln.strip() == "MOTION")
    except StopIteration:
        raise ValueError("BVH invalide : section MOTION introuvable") from None

    joints = _parse_hierarchy(" ".join(lines[:m]).split())
    if not joints:
        raise ValueError("BVH invalide : aucun joint")
    declared, frame_time, first = _parse_motion_header(lines, m + 1)

    n_cols = sum(len(j.channels) for j in joints)
    rows = [ln.split() for ln in lines[first:] if ln.strip()]
    for k, r in enumerate(rows):
        if len(r) != n_cols:
            raise ValueError(f"Frame {k} : {len(r)} valeurs, {n_cols} attendues")
    motion = np.array(rows, dtype=float).reshape(len(rows), n_cols)

    data = MocapData(joints, motion, frame_time, str(path), declared)
    if declared != data.n_frames:
        data.warnings.append(f"Frames déclarées : {declared}, lues : {data.n_frames}")
    return data
