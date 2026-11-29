"""Traitements du mouvement (logique pure, sans Tkinter).

Chaque fonction renvoie un nouveau MocapData : l'original n'est jamais modifié.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation, Slerp

from model import MocapData

HANDS = ("RightHand", "LeftHand")


# ---------------------------------------------------------------- utilitaires

def _copy(data: MocapData, **changes) -> MocapData:
    """Copie de data (tableau et avertissements dupliqués) avec modifications."""
    changes.setdefault("motion", data.motion.copy())
    changes.setdefault("warnings", list(data.warnings))
    return replace(data, **changes)


def _descendants(data: MocapData, idx: int) -> set:
    """Index de tous les descendants du joint idx."""
    found, todo = set(), [idx]
    while todo:
        cur = todo.pop()
        for i, j in enumerate(data.joints):
            if j.parent == cur and i not in found:
                found.add(i)
                todo.append(i)
    return found


def _rotation_groups(data: MocapData) -> list:
    """Joints à 3 canaux de rotation : [(colonnes, ordre Euler scipy)].

    L'ordre est lu dans CHANNELS (ex. "XYZ", majuscules = rotations intrinsèques,
    ce qui correspond à la convention BVH).
    """
    groups, start = [], 0
    for j in data.joints:
        rot = [(start + k, c[0].upper()) for k, c in enumerate(j.channels)
               if c.lower().endswith("rotation")]
        if len(rot) == 3:
            groups.append(([i for i, _ in rot], "".join(a for _, a in rot)))
        start += len(j.channels)
    return groups


# ------------------------------------------------------------- suppression d'os

def remove_joints(data: MocapData, names: list) -> MocapData:
    """Supprime les joints nommés ET tous leurs descendants (colonnes comprises).

    La racine ne peut pas être supprimée.
    """
    all_names = data.names
    unknown = [n for n in names if n not in all_names]
    if unknown:
        raise ValueError(f"Joints inconnus : {', '.join(unknown)}")
    if data.joints[0].name in names:
        raise ValueError("La racine ne peut pas être supprimée")

    drop = set()
    for n in names:
        i = all_names.index(n)
        drop |= {i} | _descendants(data, i)
    keep = [i for i in range(len(data.joints)) if i not in drop]

    new_index = {old: new for new, old in enumerate(keep)}
    joints = [replace(data.joints[i], parent=new_index.get(data.joints[i].parent, -1))
              for i in keep]

    starts = np.cumsum([0] + [len(j.channels) for j in data.joints])
    cols = np.concatenate([np.arange(starts[i], starts[i + 1]) for i in keep])
    return _copy(data, joints=joints, motion=data.motion[:, cols].copy())


def remove_fingers(data: MocapData) -> MocapData:
    """Supprime les doigts : tout ce qui descend de RightHand et LeftHand.

    Les mains elles-mêmes sont conservées. Renvoie data inchangé s'il n'y a rien à supprimer.
    """
    names = data.names
    kids = [j.name for h in HANDS if h in names
            for j in data.joints if j.parent == names.index(h)]
    return remove_joints(data, kids) if kids else data


# ------------------------------------------------------------------- recadrage

def trim(data: MocapData, start: int = 0, end: int | None = None) -> MocapData:
    """Garde les frames de start (inclus) à end (exclu), indices depuis 0."""
    end = data.n_frames if end is None else end
    if not 0 <= start < end <= data.n_frames:
        raise ValueError(f"Intervalle invalide : {start}-{end} (frames : 0-{data.n_frames})")
    return _copy(data, motion=data.motion[start:end].copy(), declared_frames=end - start)


# ------------------------------------------------------------------------- fps

def set_fps(data: MocapData, new_fps: float) -> MocapData:
    """Change la fréquence d'images, durée inchangée.

    Rotations : interpolation sphérique (Slerp, via quaternions) ; sinon : linéaire.
    """
    if new_fps <= 0:
        raise ValueError("Le fps doit être supérieur à 0")
    if data.n_frames < 2:
        raise ValueError("Il faut au moins 2 frames")
    # frame_time arrondi (0.041667 -> 24.00002 fps) : on retombe sur le fps entier
    base = round(data.fps) if abs(data.fps - round(data.fps)) < 0.01 else data.fps
    if abs(new_fps - base) < 0.01:
        return _copy(data)

    t_old = np.arange(data.n_frames) / base
    n_new = int(np.floor(t_old[-1] * new_fps + 1e-6)) + 1
    t_new = np.minimum(np.arange(n_new) / new_fps, t_old[-1])

    out = np.empty((n_new, data.motion.shape[1]))
    for c in range(out.shape[1]):
        out[:, c] = np.interp(t_new, t_old, data.motion[:, c])
    for cols, order in _rotation_groups(data):
        rots = Rotation.from_euler(order, data.motion[:, cols], degrees=True)
        out[:, cols] = Slerp(t_old, rots)(t_new).as_euler(order, degrees=True)
    return _copy(data, motion=out, frame_time=round(1.0 / new_fps, 6), declared_frames=n_new)


# --------------------------------------------------------------------- lissage

def _smooth_rotations(euler: np.ndarray, order: str, sigma: float) -> np.ndarray:
    """Lisse une série de rotations Euler via quaternions (robuste près de ±90° / ±180°)."""
    q = Rotation.from_euler(order, euler, degrees=True).as_quat()
    # q et -q = même rotation : on aligne les signes pour garder la continuité
    dots = np.einsum("ij,ij->i", q[1:], q[:-1])
    q *= np.concatenate([[1.0], np.cumprod(np.where(dots < 0, -1.0, 1.0))])[:, None]
    q = gaussian_filter1d(q, sigma, axis=0, mode="nearest")
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    return Rotation.from_quat(q).as_euler(order, degrees=True)


def smooth(data: MocapData, sigma: float) -> MocapData:
    """Lissage gaussien. sigma en frames (0 = aucun lissage).

    Rotations : lissées via quaternions. Positions : lissage direct.
    """
    if sigma < 0:
        raise ValueError("sigma doit être positif ou nul")
    if sigma == 0:
        return _copy(data)
    out = gaussian_filter1d(data.motion, sigma, axis=0, mode="nearest")
    for cols, order in _rotation_groups(data):
        out[:, cols] = _smooth_rotations(data.motion[:, cols], order, sigma)
    return _copy(data, motion=out)
