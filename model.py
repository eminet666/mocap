"""Modèle de données commun à tous les formats d'import (sans Tkinter)."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class Joint:
    """Un joint du squelette."""
    name: str
    parent: int = -1                                # index du parent, -1 pour la racine
    offset: tuple = (0.0, 0.0, 0.0)                 # position au repos, relative au parent
    channels: list = field(default_factory=list)    # ex. ["Xposition", ..., "Zrotation"]
    end_offset: tuple | None = None                 # extrémité (End Site), si présente


@dataclass(frozen=True)
class Repere:
    """Repère de coordonnées : axe haut, axe avant, main du repère, échelle."""
    up: str = "+Z"
    forward: str = "-Y"
    handedness: str = "droite"      # "droite" ou "gauche"
    scale: float = 1.0              # unités par mètre (Unity : 1, Unreal : 100)

    def describe(self) -> str:
        return f"{self.up} haut, {self.forward} avant, main {self.handedness}, {self.scale:g} unité/m"


REPERE_FICHIER = Repere()           # repère natif des BVH de ce système mocap


@dataclass
class MocapData:
    """Squelette + mouvement. motion : tableau (frames, canaux), valeurs brutes du fichier."""
    joints: list
    motion: np.ndarray
    frame_time: float
    source: str = ""
    declared_frames: int = 0
    warnings: list = field(default_factory=list)
    repere: Repere = REPERE_FICHIER

    @property
    def names(self) -> list:
        return [j.name for j in self.joints]

    @property
    def n_frames(self) -> int:
        return int(self.motion.shape[0])

    @property
    def fps(self) -> float:
        return 1.0 / self.frame_time if self.frame_time > 0 else 0.0

    @property
    def duration(self) -> float:
        return self.n_frames * self.frame_time

    def column_ranges(self) -> dict:
        """Nom du joint -> (début, fin) des colonnes dans motion."""
        ranges, start = {}, 0
        for j in self.joints:
            ranges[j.name] = (start, start + len(j.channels))
            start += len(j.channels)
        return ranges

    def labels(self) -> list:
        """Étiquette de chaque colonne : 'Hips.Xposition', ..."""
        return [f"{j.name}.{c}" for j in self.joints for c in j.channels]

    def summary(self) -> str:
        """Texte d'inspection pour l'onglet Charger."""
        return (f"Fichier : {self.source}\n"
                f"Joints  : {len(self.joints)}\n"
                f"Frames  : {self.n_frames}\n"
                f"FPS     : {self.fps:.2f}\n"
                f"Durée   : {self.duration:.2f} s\n"
                f"Repère  : {self.repere.describe()}")
