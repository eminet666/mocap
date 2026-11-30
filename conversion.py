"""Conversion de repère : axes, main (gauche/droite) et échelle (logique pure, sans Tkinter)."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
from scipy.spatial.transform import Rotation

from kinematics import joint_channels
from model import REPERE_FICHIER, MocapData, Repere

AXES = {"+X": (1, 0, 0), "-X": (-1, 0, 0), "+Y": (0, 1, 0),
        "-Y": (0, -1, 0), "+Z": (0, 0, 1), "-Z": (0, 0, -1)}

# Profils de cible (modifiables). "Personnalisé" = un Repere construit par l'utilisateur.
PROFILS = {
    "Brut": REPERE_FICHIER,
    "Unity": Repere("+Y", "+Z", "gauche", 1.0),
    "Unreal": Repere("+Z", "+X", "gauche", 100.0),
    "TouchDesigner": Repere("+Y", "-Z", "droite", 1.0),
}


def basis(rep: Repere) -> np.ndarray:
    """Matrice 3x3 dont les colonnes sont les directions droite, haut, avant (en axes du repère)."""
    if rep.up not in AXES or rep.forward not in AXES:
        raise ValueError(f"Axe inconnu : {rep.up} / {rep.forward} (valeurs : {', '.join(AXES)})")
    if rep.handedness not in ("droite", "gauche"):
        raise ValueError("La main du repère doit être 'droite' ou 'gauche'")
    if rep.scale <= 0:
        raise ValueError("L'échelle doit être supérieure à 0")
    up, fwd = np.array(AXES[rep.up], float), np.array(AXES[rep.forward], float)
    if up @ fwd != 0:
        raise ValueError("Les axes haut et avant doivent être différents")
    sens = 1.0 if rep.handedness == "gauche" else -1.0
    return np.column_stack([sens * np.cross(up, fwd), up, fwd])


def change_matrix(src: Repere, dst: Repere):
    """Renvoie (M, k) tels que p_dst = k * M @ p_src."""
    return basis(dst) @ basis(src).T, dst.scale / src.scale


def convert_axes(data: MocapData, dst: Repere) -> MocapData:
    """Convertit squelette, positions et rotations du repère de data vers dst.

    Rotations : R' = M R M^T (même mouvement physique, exprimé dans le nouveau repère).
    Les angles Euler gardent l'ordre lu dans CHANNELS.
    """
    M, k = change_matrix(data.repere, dst)

    def vec(v):
        return None if v is None else tuple(float(x) for x in k * (M @ np.array(v)))

    joints = [replace(j, offset=vec(j.offset), end_offset=vec(j.end_offset))
              for j in data.joints]
    motion = data.motion.copy()
    for info in joint_channels(data):
        if info["pos"]:
            motion[:, info["pos"]] = (k * motion[:, info["pos"]]) @ M.T
        if info["rot"]:
            rot = Rotation.from_euler(info["order"], motion[:, info["rot"]], degrees=True)
            new = Rotation.from_matrix(M @ rot.as_matrix() @ M.T)
            motion[:, info["rot"]] = new.as_euler(info["order"], degrees=True)
    return replace(data, joints=joints, motion=motion, repere=dst, warnings=list(data.warnings))
