"""Construction des données à exporter (logique pure, sans Tkinter)."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.spatial.transform import Rotation

from kinematics import joint_channels, world_positions
from model import MocapData

ROTATIONS = ("euler", "quaternion")


@dataclass
class ExportOptions:
    """Options communes aux exports CSV / JSON / NPY."""
    rotation: str = "euler"          # "euler" (degrés, ordre du fichier) ou "quaternion" (x, y, z, w)
    world_positions: bool = False    # ajoute les positions monde de chaque joint
    delimiter: str = ","             # CSV : "," ou ";" (Excel français)
    decimal: str = "."               # CSV : "." ou "," (Excel français)
    decimals: int = 6                # nombre de décimales écrites (0 à 12)


@dataclass
class Arrays:
    """Données à exporter, regroupées par type."""
    root_name: str
    root: np.ndarray | None                          # (frames, 3) position de la racine
    rot_names: list = field(default_factory=list)    # joints qui ont une rotation
    rot_axes: list = field(default_factory=list)     # par joint : "XYZ" (Euler) ou "xyzw"
    rot: list = field(default_factory=list)          # par joint : (frames, 3 ou 4)
    world: np.ndarray | None = None                  # (frames, joints, 3)


def fps_of(data: MocapData) -> float:
    """fps du mouvement ; 0.041667 s est traité comme 24 fps exact."""
    return float(round(data.fps)) if abs(data.fps - round(data.fps)) < 0.01 else round(data.fps, 4)


def times_of(data: MocapData) -> np.ndarray:
    """Temps de chaque frame, en secondes."""
    return np.arange(data.n_frames) / fps_of(data)


def _quaternions(euler: np.ndarray, order: str) -> np.ndarray:
    """Quaternions (x, y, z, w) sans saut de signe entre frames."""
    q = Rotation.from_euler(order, euler, degrees=True).as_quat()
    dots = np.einsum("ij,ij->i", q[1:], q[:-1])
    q *= np.concatenate([[1.0], np.cumprod(np.where(dots < 0, -1.0, 1.0))])[:, None]
    return -q if q[0, 3] < 0 else q


def build_arrays(data: MocapData, opts: ExportOptions) -> Arrays:
    """Extrait racine, rotations (Euler ou quaternions) et positions monde éventuelles."""
    if opts.rotation not in ROTATIONS:
        raise ValueError(f"Rotation inconnue : {opts.rotation} (valeurs : {', '.join(ROTATIONS)})")
    if not 0 <= opts.decimals <= 12:
        raise ValueError("Le nombre de décimales doit être compris entre 0 et 12")
    if data.n_frames < 1:
        raise ValueError("Aucune frame à exporter")

    info = joint_channels(data)
    pos = info[0]["pos"]
    arr = Arrays(data.joints[0].name, data.motion[:, pos].copy() if pos else None)
    for joint, inf in zip(data.joints, info):
        if not inf["rot"]:
            continue
        euler = data.motion[:, inf["rot"]]
        arr.rot_names.append(joint.name)
        if opts.rotation == "euler":
            arr.rot_axes.append(inf["order"])
            arr.rot.append(euler.copy())
        else:
            arr.rot_axes.append("xyzw")
            arr.rot.append(_quaternions(euler, inf["order"]))
    if opts.world_positions:
        arr.world = world_positions(data)
    return arr


def to_table(data: MocapData, arr: Arrays, opts: ExportOptions) -> tuple:
    """Aplatit en tableau 2D -> (noms de colonnes, valeurs de forme (frames, colonnes)).

    Colonnes : Hips_Xposition..., puis Joint_Xrotation... (ou Joint_qx...), puis Joint_wx... (monde).
    """
    cols, blocks = [], []
    if arr.root is not None:
        cols += [f"{arr.root_name}_{a}position" for a in "XYZ"]
        blocks.append(arr.root)
    for name, axes, values in zip(arr.rot_names, arr.rot_axes, arr.rot):
        if len(axes) == 3:
            cols += [f"{name}_{a}rotation" for a in axes]
        else:
            cols += [f"{name}_q{a}" for a in axes]
        blocks.append(values)
    if arr.world is not None:
        for name in data.names:
            cols += [f"{name}_w{a}" for a in "xyz"]
        blocks.append(arr.world.reshape(data.n_frames, -1))
    return cols, np.hstack(blocks)
