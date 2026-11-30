"""Cinématique directe : positions monde des joints (logique pure, sans Tkinter)."""
from __future__ import annotations

import numpy as np
from scipy.spatial.transform import Rotation

from model import MocapData


def joint_channels(data: MocapData) -> list:
    """Pour chaque joint : {'pos': colonnes [X, Y, Z] ou None, 'rot': colonnes, 'order': 'XYZ'}.

    'rot' est vide s'il n'y a pas exactement 3 canaux de rotation ;
    'order' est l'ordre Euler lu dans CHANNELS (majuscules = rotations intrinsèques).
    """
    info, start = [], 0
    for j in data.joints:
        pos = {c[0].upper(): start + k for k, c in enumerate(j.channels)
               if c.lower().endswith("position")}
        rot = [(start + k, c[0].upper()) for k, c in enumerate(j.channels)
               if c.lower().endswith("rotation")]
        ok = len(rot) == 3
        info.append({
            "pos": [pos[a] for a in "XYZ"] if set(pos) == set("XYZ") else None,
            "rot": [c for c, _ in rot] if ok else [],
            "order": "".join(a for _, a in rot) if ok else "",
        })
        start += len(j.channels)
    return info


def local_rotations(data: MocapData) -> np.ndarray:
    """Matrices de rotation locales, forme (frames, joints, 3, 3)."""
    out = np.tile(np.eye(3), (data.n_frames, len(data.joints), 1, 1))
    for i, info in enumerate(joint_channels(data)):
        if info["rot"]:
            out[:, i] = Rotation.from_euler(
                info["order"], data.motion[:, info["rot"]], degrees=True).as_matrix()
    return out


def world_positions(data: MocapData) -> np.ndarray:
    """Positions monde des joints, forme (frames, joints, 3).

    Racine : position lue dans ses canaux (absolue). Autres joints : OFFSET du squelette.
    Les canaux de position des joints non racine sont ignorés.
    """
    rot_local = local_rotations(data)
    rot_world = np.empty_like(rot_local)
    pos = np.zeros((data.n_frames, len(data.joints), 3))
    info = joint_channels(data)
    for i, j in enumerate(data.joints):          # un parent précède toujours ses enfants
        if j.parent < 0:
            rot_world[:, i] = rot_local[:, i]
            if info[i]["pos"]:
                pos[:, i] = data.motion[:, info[i]["pos"]]
        else:
            p = j.parent
            rot_world[:, i] = rot_world[:, p] @ rot_local[:, i]
            pos[:, i] = pos[:, p] + rot_world[:, p] @ np.array(j.offset)
    return pos
