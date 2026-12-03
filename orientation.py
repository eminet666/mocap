"""Orientation du départ : tourne tout le mouvement autour de la verticale (logique pure, sans Tkinter).

À utiliser sur le repère natif du fichier (+Z haut, -Y avant), donc avant toute conversion de repère.
"""
from __future__ import annotations

import logging
from dataclasses import replace

import numpy as np
from scipy.spatial.transform import Rotation

from kinematics import joint_channels, world_positions
from model import REPERE_FICHIER, MocapData

HANCHES = ("RightUpLeg", "LeftUpLeg")
log = logging.getLogger("mocap.orientation")


def _normaliser(angle: float) -> float:
    """Angle ramené dans [-180, 180)."""
    return (angle + 180.0) % 360.0 - 180.0


def cap_depart(data: MocapData) -> float:
    """Cap du corps à la frame 0, en degrés : 0 = face à l'avant natif (-Y), positif = vers la gauche
    vue de dessus. Déduit de l'axe des hanches (droite -> gauche), donc indépendant de la tête et des bras."""
    manquants = [n for n in HANCHES if n not in data.names]
    if manquants:
        raise ValueError(f"Joints introuvables pour calculer le cap : {', '.join(manquants)}")
    p = world_positions(data)[0]
    droite = p[data.names.index("RightUpLeg")] - p[data.names.index("LeftUpLeg")]
    avant = np.array([-droite[1], droite[0]])             # haut x droite
    return _normaliser(float(np.degrees(np.arctan2(avant[1], avant[0])) + 90.0))


def orienter(data: MocapData, decalage: float = 0.0) -> MocapData:
    """Tourne le mouvement pour que le cap de la frame 0 devienne `decalage` (0 = face à l'avant natif).

    Racine : sa position tourne autour de sa position de départ (le danseur ne change pas d'endroit
    au départ) et sa rotation est composée avec la rotation verticale. Les autres joints sont inchangés.
    """
    if data.repere != REPERE_FICHIER:
        raise ValueError("L'orientation du départ se fait avant le changement de repère")
    delta = _normaliser(decalage - cap_depart(data))
    rz = Rotation.from_euler("Z", delta, degrees=True)
    info = joint_channels(data)[0]
    motion = data.motion.copy()
    if info["pos"]:
        p = motion[:, info["pos"]]
        p0 = p[0].copy()
        motion[:, info["pos"]] = p0 + rz.apply(p - p0)
    if info["rot"]:
        r = Rotation.from_euler(info["order"], motion[:, info["rot"]], degrees=True)
        motion[:, info["rot"]] = (rz * r).as_euler(info["order"], degrees=True)
    log.info("rotation de %.1f° autour de la verticale (cap %.1f° → %.1f°)",
             delta, cap_depart(data), decalage)
    return replace(data, motion=motion, warnings=list(data.warnings))
