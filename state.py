"""État partagé de l'application et textes d'inspection (logique pure, sans Tkinter)."""
from __future__ import annotations

from pathlib import Path

from exporters.table import fps_of
from importers import IMPORTERS
from model import MocapData
from processing import remove_fingers


class Session:
    """Données chargées ; les abonnés (fonctions sans argument) sont prévenus à chaque changement."""

    def __init__(self):
        self.source: MocapData | None = None
        self.path: Path | None = None
        self._listeners: list = []

    def subscribe(self, callback) -> None:
        self._listeners.append(callback)

    def set_source(self, data: MocapData, path) -> None:
        self.source, self.path = data, Path(path)
        for callback in list(self._listeners):
            callback()


def supported_formats() -> list:
    """Extensions de fichiers que l'application sait ouvrir (ex. ['.bvh'])."""
    return sorted(IMPORTERS)


def finger_names(data: MocapData) -> set:
    """Noms des joints de doigts (ceux que remove_fingers supprime)."""
    return set(data.names) - set(remove_fingers(data).names)


def inspection(data: MocapData) -> list:
    """Lignes (libellé, valeur) décrivant le mouvement, pour l'onglet Charger."""
    fingers = len(finger_names(data))
    joints = str(len(data.joints))
    if fingers:
        joints += f" ({len(data.joints) - fingers} corps + {fingers} doigts)"
    minutes, secondes = divmod(data.duration, 60)
    duree = f"{data.duration:.2f} s" + (f" ({int(minutes)} min {secondes:.0f} s)" if minutes else "")
    rows = [("Fichier", Path(data.source).name),
            ("Joints", joints),
            ("Frames", str(data.n_frames)),
            ("FPS", f"{fps_of(data):g}"),
            ("Durée", duree),
            ("Colonnes de données", str(data.motion.shape[1])),
            ("Repère", data.repere.describe())]
    if data.warnings:
        rows.append(("Avertissements", " ; ".join(data.warnings)))
    return rows
