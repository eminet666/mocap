"""Mapping des noms d'os vers un autre rig, via profils JSON (logique pure, sans Tkinter).

Le mapping ne fait que renommer : la hiérarchie et le mouvement ne changent pas.
"""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field, replace
from pathlib import Path

from model import MocapData
from processing import remove_joints

POLITIQUES = ("garder", "supprimer")


@dataclass
class MappingProfile:
    """Profil de mapping : nom source -> nom cible."""
    name: str
    bones: dict = field(default_factory=dict)
    unmapped: str = "garder"        # os absents du profil : "garder" ou "supprimer"
    description: str = ""


def load_profile(path) -> MappingProfile:
    """Charge un profil JSON ({"nom", "description", "non_mappes", "os": {source: cible}})."""
    path = Path(path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as err:
        raise ValueError(f"{path.name} : fichier illisible ({err})") from None
    bones = raw.get("os") if isinstance(raw, dict) else None
    if (not isinstance(bones, dict) or not bones
            or not all(isinstance(k, str) and isinstance(v, str) and v for k, v in bones.items())):
        raise ValueError(f"{path.name} : 'os' doit être un dictionnaire non vide source -> cible")
    unmapped = raw.get("non_mappes", "garder")
    if unmapped not in POLITIQUES:
        raise ValueError(f"{path.name} : 'non_mappes' doit être 'garder' ou 'supprimer'")
    doubles = [v for v, n in Counter(bones.values()).items() if n > 1]
    if doubles:
        raise ValueError(f"{path.name} : noms cibles en double : {', '.join(doubles)}")
    return MappingProfile(str(raw.get("nom", path.stem)), bones, unmapped,
                          str(raw.get("description", "")))


def load_profiles(folder) -> tuple:
    """Charge tous les .json d'un dossier -> ({nom: profil}, [messages d'erreur])."""
    profiles, errors = {}, []
    for path in sorted(Path(folder).glob("*.json")):
        try:
            p = load_profile(path)
            profiles[p.name] = p
        except ValueError as err:
            errors.append(str(err))
    return profiles, errors


def mapping_report(data: MocapData, profile: MappingProfile) -> dict:
    """Prévisualise l'effet d'un profil, sans rien modifier.

    renamed  : joints renommés            missing : os du profil absents du squelette
    unmapped : joints absents du profil   removed : joints qui seront supprimés
    kept     : joints non mappés conservés car parents d'un joint mappé (politique 'supprimer')
    """
    names = data.names
    renamed = [n for n in names if n in profile.bones]
    report = {"renamed": renamed,
              "missing": [n for n in profile.bones if n not in names],
              "unmapped": [n for n in names if n not in profile.bones],
              "removed": [], "kept": []}
    if profile.unmapped == "supprimer":
        mapped = set(renamed)
        below = [False] * len(data.joints)          # a un descendant mappé ?
        for i in reversed(range(len(data.joints))):
            j = data.joints[i]
            if j.parent >= 0 and (below[i] or j.name in mapped):
                below[j.parent] = True
        for i, j in enumerate(data.joints):
            if j.name not in mapped:
                report["kept" if below[i] else "removed"].append(j.name)
    return report


def apply_mapping(data: MocapData, profile: MappingProfile) -> MocapData:
    """Renomme les joints selon le profil (et supprime les non mappés si demandé)."""
    report = mapping_report(data, profile)
    if not report["renamed"]:
        raise ValueError(f"Aucun os du squelette ne correspond au profil « {profile.name} »")
    if report["removed"]:
        data = remove_joints(data, report["removed"])
    joints = [replace(j, name=profile.bones.get(j.name, j.name)) for j in data.joints]
    doubles = [n for n, c in Counter(j.name for j in joints).items() if c > 1]
    if doubles:
        raise ValueError(f"Noms en double après mapping : {', '.join(doubles)}")
    return replace(data, joints=joints, warnings=list(data.warnings))
