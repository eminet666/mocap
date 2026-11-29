"""Registre des importeurs : un module par format (extension -> fonction)."""
from pathlib import Path

from model import MocapData
from importers.bvh_parser import load_bvh

IMPORTERS = {".bvh": load_bvh}      # plus tard : ".fbx", ".blend"


def load_mocap(path) -> MocapData:
    """Choisit l'importeur selon l'extension du fichier."""
    ext = Path(path).suffix.lower()
    if ext not in IMPORTERS:
        raise ValueError(f"Format non géré : {ext} (gérés : {', '.join(IMPORTERS)})")
    return IMPORTERS[ext](path)
