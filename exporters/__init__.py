"""Registre des exporteurs : un module par famille de formats."""
from exporters.bvh_writer import write_bvh
from exporters.csv_json_npy import write_csv, write_json, write_npy
from exporters.table import ExportOptions
from model import MocapData

EXPORTERS = {"csv": write_csv, "json": write_json, "npy": write_npy, "bvh": write_bvh}   # plus tard : "fbx"


def export_data(data: MocapData, path, fmt: str, opts: ExportOptions | None = None) -> list:
    """Exporte data au format fmt. Renvoie la liste des fichiers écrits."""
    if fmt not in EXPORTERS:
        raise ValueError(f"Format d'export inconnu : {fmt} (disponibles : {', '.join(EXPORTERS)})")
    return EXPORTERS[fmt](data, path, opts)
