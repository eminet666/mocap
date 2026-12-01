"""Registre des exporteurs : un module par famille de formats."""
import logging
from pathlib import Path

from exporters.bvh_writer import write_bvh
from exporters.csv_json_npy import write_csv, write_json, write_npy
from exporters.table import ExportOptions
from logbridge import OK
from model import MocapData

EXPORTERS = {"csv": write_csv, "json": write_json, "npy": write_npy, "bvh": write_bvh}   # plus tard : "fbx"
log = logging.getLogger("mocap.export")


def _taille(path) -> str:
    octets = Path(path).stat().st_size
    return f"{octets / 1024:.0f} Ko" if octets < 1024 * 1024 else f"{octets / 1024 / 1024:.1f} Mo"


def export_data(data: MocapData, path, fmt: str, opts: ExportOptions | None = None) -> list:
    """Exporte data au format fmt. Renvoie la liste des fichiers écrits (et les écrit dans le journal)."""
    if fmt not in EXPORTERS:
        raise ValueError(f"Format d'export inconnu : {fmt} (disponibles : {', '.join(EXPORTERS)})")
    log.info("export %s : %d joints, %d frames…", fmt.upper(), len(data.joints), data.n_frames)
    fichiers = EXPORTERS[fmt](data, path, opts)
    for f in fichiers:
        log.log(OK, "%s écrit (%s)", Path(f).name, _taille(f))
    return fichiers
