"""Export FBX via Blender en ligne de commande (logique pure, sans Tkinter).

Chaîne : data -> BVH temporaire -> Blender (import BVH, export FBX) -> fichier .fbx.
Les axes sont gérés par Blender : data doit être dans un repère main droite
(Brut, TouchDesigner ou personnalisé). Les repères main gauche (Unity, Unreal) sont refusés.
"""
from __future__ import annotations

import glob
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from exporters.bvh_writer import write_bvh
from exporters.table import ExportOptions, fps_of
from kinematics import joint_channels
from model import MocapData

SCRIPTS = Path(__file__).resolve().parents[1] / "blender_scripts"
MARQUEUR_OK = "MOCAP_FBX_OK"


@dataclass
class FbxOptions:
    """Réglages d'export FBX (valeurs recommandées par Blender pour Unity et Unreal)."""
    axis_forward: str = "-Z"                       # axes écrits dans le FBX
    axis_up: str = "Y"
    global_scale: float = 1.0
    apply_scale_options: str = "FBX_SCALE_UNITS"   # l'échelle des unités va dans l'en-tête du FBX
    add_leaf_bones: bool = False                   # pas d'os supplémentaire au bout des chaînes
    primary_bone_axis: str = "Y"
    secondary_bone_axis: str = "X"
    armature_name: str | None = None               # défaut : nom du fichier
    timeout: int = 300                             # secondes


def _version_key(path: Path) -> tuple:
    return tuple(int(n) for n in re.findall(r"\d+", path.parent.name)) or (0,)


def find_blender(chemin=None) -> Path | None:
    """Cherche blender.exe : chemin donné (sans repli s'il est faux), sinon variable BLENDER_PATH,
    PATH, puis dossiers par défaut de Windows (version la plus récente)."""
    if chemin:
        return Path(chemin) if Path(chemin).is_file() else None
    env = os.environ.get("BLENDER_PATH")
    if env and Path(env).is_file():
        return Path(env)
    trouve = shutil.which("blender")
    if trouve:
        return Path(trouve)
    bases = {os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"), r"C:\Program Files"}
    cands = [Path(p) for b in bases if b
             for p in glob.glob(str(Path(b) / "Blender Foundation" / "Blender *" / "blender.exe"))]
    return max(cands, key=_version_key) if cands else None


def blender_version(exe) -> str:
    """Première ligne de `blender --version` (ex. 'Blender 5.0.0')."""
    out = subprocess.run([str(exe), "--version"], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=60)
    return (out.stdout.strip().splitlines() or ["version inconnue"])[0]


def run_script(exe, script, config: dict, timeout: int = 300, log=None) -> list:
    """Lance un script Python dans Blender (mode sans interface) -> lignes de sortie.

    log(ligne) est appelé en direct pour chaque ligne (pour le Journal).
    Lève RuntimeError en cas d'échec ou de dépassement du délai.
    """
    with tempfile.TemporaryDirectory() as tmp:
        cfg = Path(tmp) / "options.json"
        cfg.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
        cmd = [str(exe), "--background", "--factory-startup", "--python-exit-code", "1",
               "--python", str(script), "--", str(cfg)]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                encoding="utf-8", errors="replace",
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        delai = threading.Event()
        timer = threading.Timer(timeout, lambda: (delai.set(), proc.kill()))
        timer.start()
        lignes = []
        try:
            for ligne in proc.stdout:
                lignes.append(ligne.rstrip())
                if log:
                    log(lignes[-1])
            proc.wait()
        finally:
            timer.cancel()
    if delai.is_set():
        raise RuntimeError(f"Blender n'a pas terminé en {timeout} s : opération annulée")
    if proc.returncode != 0:
        raise RuntimeError(f"Blender a échoué (code {proc.returncode}). Dernières lignes :\n"
                           + "\n".join(lignes[-15:]))
    return lignes


def _rigid(data: MocapData) -> MocapData:
    """Squelette rigide : positions des joints non racine = leurs OFFSET (comme dans notre cinématique)."""
    motion = data.motion.copy()
    for joint, info in zip(data.joints, joint_channels(data)):
        if joint.parent >= 0 and info["pos"]:
            motion[:, info["pos"]] = np.array(joint.offset)
    return replace(data, motion=motion, warnings=list(data.warnings))


def _axis(a: str) -> str:
    """'+Z' -> 'Z', '-Y' -> '-Y' (format des opérateurs Blender)."""
    return a[1] if a[0] == "+" else a


def _opposite(a: str) -> str:
    return ("-" if a[0] == "+" else "+") + a[1]


def export_fbx(data: MocapData, path, opts: FbxOptions | None = None, blender=None, log=None) -> list:
    """Écrit un .fbx via Blender. Renvoie [chemin du fichier]."""
    opts = opts or FbxOptions()
    rep = data.repere
    if rep.handedness != "droite":
        raise ValueError("L'export FBX via Blender demande un repère main droite "
                         "(Brut ou TouchDesigner) : Blender gère lui-même les axes du FBX")
    exe = find_blender(blender)
    if exe is None:
        raise RuntimeError("Blender introuvable : installe-le ou indique le chemin de blender.exe")
    path = Path(path).with_suffix(".fbx")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        [bvh] = write_bvh(_rigid(data), tmp / "entree", ExportOptions(decimals=6))
        sortie = tmp / "sortie.fbx"
        config = {
            "bvh": str(bvh), "fbx": str(sortie), "fps": fps_of(data),
            "armature_name": opts.armature_name or path.stem,
            # Blender place l'avant d'un BVH sur +Y : on donne l'opposé de l'avant du personnage
            # pour qu'il regarde vers -Y, convention de Blender (face à la vue de face).
            "import_forward": _axis(_opposite(rep.forward)), "import_up": _axis(rep.up),
            "import_scale": 1.0 / rep.scale,
            "export": {"axis_forward": opts.axis_forward, "axis_up": opts.axis_up,
                       "global_scale": opts.global_scale,
                       "apply_scale_options": opts.apply_scale_options,
                       "add_leaf_bones": opts.add_leaf_bones,
                       "primary_bone_axis": opts.primary_bone_axis,
                       "secondary_bone_axis": opts.secondary_bone_axis},
        }
        lignes = run_script(exe, SCRIPTS / "bvh_to_fbx.py", config, opts.timeout, log)
        if not any(MARQUEUR_OK in ligne for ligne in lignes) or not sortie.is_file():
            raise RuntimeError("Blender n'a pas produit le FBX. Dernières lignes :\n"
                               + "\n".join(lignes[-15:]))
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(sortie), str(path))
    return [path]
