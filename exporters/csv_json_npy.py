"""Exports CSV, JSON et NPY (logique pure, sans Tkinter).

Les données doivent avoir été préparées avant (repère, mapping, fps...) :
l'export écrit ce qu'il reçoit.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

from exporters.table import ExportOptions, build_arrays, fps_of, times_of, to_table
from model import MocapData


def _round(a, decimals: int) -> np.ndarray:
    """Arrondi sans « -0.0 »."""
    return np.round(a, decimals) + 0.0


def _meta(data: MocapData, opts: ExportOptions) -> dict:
    """Informations décrivant l'export (JSON et fichier _meta du NPY)."""
    r = data.repere
    return {
        "source": Path(data.source).name,
        "fps": fps_of(data),
        "frame_time": data.frame_time,
        "frames": data.n_frames,
        "duree_s": round(data.n_frames / fps_of(data), 4),
        "repere": {"haut": r.up, "avant": r.forward, "main": r.handedness, "echelle": r.scale},
        "rotation": opts.rotation,
        "angles": "degrés" if opts.rotation == "euler" else "quaternions x, y, z, w (w en dernier)",
        "positions_monde": opts.world_positions,
    }


def write_csv(data: MocapData, path, opts: ExportOptions | None = None) -> list:
    """Écrit un CSV : frame, time, puis une colonne par canal. Renvoie les fichiers écrits."""
    opts = opts or ExportOptions()
    if opts.delimiter == opts.decimal:
        raise ValueError("Le séparateur de colonnes et le séparateur décimal doivent être différents")
    arr = build_arrays(data, opts)
    cols, values = to_table(data, arr, opts)
    path = Path(path).with_suffix(".csv")
    d, dec = opts.decimals, opts.decimal
    values, times = _round(values, d), times_of(data)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, delimiter=opts.delimiter)
        writer.writerow(["frame", "time"] + cols)
        for k, row in enumerate(values):
            cells = [f"{v:.{d}f}".replace(".", dec) for v in row]
            writer.writerow([k, f"{times[k]:.6f}".replace(".", dec)] + cells)
    return [path]


def write_json(data: MocapData, path, opts: ExportOptions | None = None) -> list:
    """Écrit un JSON : meta, squelette (offsets), puis une entrée par frame."""
    opts = opts or ExportOptions()
    arr = build_arrays(data, opts)
    d, names, times = opts.decimals, data.names, times_of(data)
    rot = [_round(a, d) for a in arr.rot]
    root = None if arr.root is None else _round(arr.root, d)
    world = None if arr.world is None else _round(arr.world, d)

    frames = []
    for k in range(data.n_frames):
        frame = {"t": round(float(times[k]), 6)}
        if root is not None:
            frame["racine"] = root[k].tolist()
        frame["rotations"] = [a[k].tolist() for a in rot]
        if world is not None:
            frame["monde"] = world[k].tolist()
        frames.append(frame)

    doc = {
        "meta": _meta(data, opts),
        "squelette": [{"nom": j.name,
                       "parent": names[j.parent] if j.parent >= 0 else None,
                       "offset": _round(np.array(j.offset), d).tolist()} for j in data.joints],
        "joints_rotation": arr.rot_names,
        "axes_rotation": arr.rot_axes,
        "frames": frames,
    }
    path = Path(path).with_suffix(".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    return [path]


def write_npy(data: MocapData, path, opts: ExportOptions | None = None) -> list:
    """Écrit un .npy (frames x colonnes, comme le CSV sans frame/time) + un _meta.json."""
    opts = opts or ExportOptions()
    arr = build_arrays(data, opts)
    cols, values = to_table(data, arr, opts)
    path = Path(path).with_suffix(".npy")
    np.save(path, values)
    meta = _meta(data, opts)
    meta["colonnes"] = cols
    meta["forme"] = list(values.shape)
    meta_path = path.with_name(path.stem + "_meta.json")
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return [path, meta_path]
