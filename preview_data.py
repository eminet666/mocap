"""Données de prévisualisation : squelette par frame et courbes (logique pure, sans Tkinter)."""
from __future__ import annotations

import numpy as np

from kinematics import joint_channels, world_positions
from model import MocapData

POS = " [position]"     # suffixe du choix « positions de la racine »


class Squelette:
    """Positions monde précalculées + géométrie d'affichage."""

    def __init__(self, data: MocapData):
        self.pos = world_positions(data)                          # (frames, joints, 3)
        liens = [(j.parent, i) for i, j in enumerate(data.joints) if j.parent >= 0]
        self.a = np.array([p for p, _ in liens], dtype=int)       # parent de chaque os
        self.b = np.array([c for _, c in liens], dtype=int)       # enfant de chaque os
        plat = self.pos.reshape(-1, 3)
        self.lo, self.hi = plat.min(axis=0), plat.max(axis=0)
        self.rel = float(np.abs(self.pos - self.pos[:, :1]).max())  # étendue max autour de la racine

    def points(self, frame: int) -> np.ndarray:
        """Positions des joints à la frame, forme (joints, 3)."""
        return self.pos[frame]

    def segments(self, frame: int) -> np.ndarray:
        """Os de la frame, forme (os, 2, 3)."""
        p = self.pos[frame]
        return np.stack([p[self.a], p[self.b]], axis=1)

    def box(self, frame: int, suivre: bool = True):
        """Centre (3,) et demi-côté du cube d'affichage (axes à échelle égale)."""
        if suivre:
            demi = max(self.rel, (self.hi[2] - self.lo[2]) / 2) * 1.1
            centre = np.array([*self.pos[frame, 0, :2], (self.lo[2] + self.hi[2]) / 2])
        else:
            demi = float((self.hi - self.lo).max()) / 2 * 1.1
            centre = (self.lo + self.hi) / 2
        return centre, max(demi, 0.1)


def curve_choices(data: MocapData) -> list:
    """Choix proposés : positions de la racine, puis chaque joint (rotations)."""
    return [data.names[0] + POS] + data.names


def channel_curves(data: MocapData, choix: str) -> list:
    """Courbes d'un choix : liste de (nom du canal, valeurs). Rotations en degrés dépliés."""
    pos = choix.endswith(POS)
    idx = data.names.index(choix[:-len(POS)] if pos else choix)
    info = joint_channels(data)[idx]
    cols = (info["pos"] or []) if pos else info["rot"]
    labels = data.labels()
    out = []
    for c in cols:
        y = data.motion[:, c]
        if not pos:
            y = np.degrees(np.unwrap(np.radians(y)))     # évite les sauts ±180°
        out.append((labels[c].split(".", 1)[1], y))
    return out
