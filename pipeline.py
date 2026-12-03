"""Chaîne de traitements de l'onglet Traiter (logique pure, sans Tkinter).

Ordre fixe : recadrage -> orientation -> suppression d'os -> fps -> lissage.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from model import MocapData
from orientation import orienter
from processing import remove_fingers, remove_joints, set_fps, smooth, trim

log = logging.getLogger("mocap.pipeline")


@dataclass(frozen=True)
class Reglages:
    """Réglages des traitements. Tout est optionnel : les valeurs par défaut ne font rien (sauf doigts)."""
    recadrer: bool = False
    debut: int = 0                  # première frame gardée (incluse)
    fin: int | None = None          # dernière frame (exclue), None = jusqu'à la fin
    orienter: bool = False          # tourner le mouvement pour que la frame 0 regarde vers l'avant
    cap: float = 0.0                # cap voulu à la frame 0 en degrés (0 = avant natif)
    doigts: bool = True             # supprimer les doigts (mains conservées)
    os: tuple = ()                  # autres os à supprimer (avec leurs descendants)
    fps: float | None = None        # nouveau fps, None = inchangé
    lissage_s: float = 0.0          # écart-type du lissage gaussien en secondes, 0 = aucun


def _etape(nom: str, fonction, data: MocapData, *args) -> MocapData:
    """Exécute une étape, la chronomètre et l'écrit dans le journal."""
    t0 = time.perf_counter()
    out = fonction(data, *args)
    log.info("%s : %d joints, %d frames (%.2f s)", nom, len(out.joints), out.n_frames,
             time.perf_counter() - t0)
    return out


def executer(data: MocapData, r: Reglages) -> MocapData:
    """Applique les réglages à data (non modifié) et renvoie le nouveau MocapData."""
    out = data
    if r.recadrer:
        out = _etape(f"recadrage {r.debut}→{r.fin}", trim, out, r.debut, r.fin)
    if r.orienter:
        out = _etape(f"orientation du départ (cap {r.cap:g}°)", orienter, out, r.cap)
    if r.doigts:
        out = _etape("suppression des doigts", remove_fingers, out)
    if r.os:
        out = _etape(f"suppression de {len(r.os)} os", remove_joints, out, list(r.os))
    if r.fps:
        out = _etape(f"fps → {r.fps:g}", set_fps, out, r.fps)
    if r.lissage_s > 0:
        sigma = r.lissage_s * out.fps                    # secondes -> frames
        out = _etape(f"lissage {r.lissage_s:g} s (σ = {sigma:.1f} frames)", smooth, out, sigma)
    return out


def decrire(r: Reglages) -> list:
    """Étapes actives, en texte (pour le Journal). Liste vide = rien à faire."""
    etapes = []
    if r.recadrer:
        etapes.append(f"recadrage {r.debut}→{r.fin}")
    if r.orienter:
        etapes.append(f"orientation du départ (cap {r.cap:g}°)")
    if r.doigts:
        etapes.append("suppression des doigts")
    if r.os:
        etapes.append(f"suppression de {len(r.os)} os (+ enfants)")
    if r.fps:
        etapes.append(f"fps → {r.fps:g}")
    if r.lissage_s > 0:
        etapes.append(f"lissage {r.lissage_s:g} s")
    return etapes


def decalage(data: MocapData, r: Reglages) -> float:
    """Temps (s) de la source correspondant à la frame 0 du résultat (non nul si recadrage)."""
    return r.debut * data.frame_time if r.recadrer else 0.0
