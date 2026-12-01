"""Plan d'export : repère cible, mapping, format, puis écriture (logique pure, sans Tkinter)."""
from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from conversion import basis, convert_axes
from exporters import export_data
from exporters.fbx_blender import FbxOptions, export_fbx
from exporters.table import ExportOptions
from logbridge import OK
from mapping import MappingProfile, apply_mapping, mapping_report
from model import REPERE_FICHIER, MocapData, Repere

FORMATS = ("csv", "json", "npy", "bvh", "fbx")
log = logging.getLogger("mocap.export")


@dataclass
class Plan:
    """Tout ce qu'il faut pour un export."""
    format: str = "csv"
    repere: Repere = REPERE_FICHIER
    profil: MappingProfile | None = None                # None = pas de mapping
    opts: ExportOptions = field(default_factory=ExportOptions)
    fbx: FbxOptions = field(default_factory=FbxOptions)
    blender: str | None = None                          # chemin de blender.exe, None = détection


def verifier(plan: Plan) -> None:
    """Contrôles rapides avant tout calcul. Lève ValueError avec un message clair."""
    if plan.format not in FORMATS:
        raise ValueError(f"Format inconnu : {plan.format} (disponibles : {', '.join(FORMATS)})")
    basis(plan.repere)                                  # valide axes, main et échelle
    if plan.format == "fbx" and plan.repere.handedness != "droite":
        raise ValueError("FBX : choisis un repère main droite (Brut ou TouchDesigner), "
                         "Blender gère lui-même les axes du FBX")


def nom_valide(nom: str) -> str:
    """Nom de fichier sans extension. Lève ValueError s'il est vide ou contient un caractère interdit."""
    nom = nom.strip()
    if not nom or nom.endswith(".") or re.search(r'[\\/:*?"<>|]', nom):
        raise ValueError('Nom de fichier invalide (vide, ou contenant \\ / : * ? " < > |)')
    return nom


def nom_par_defaut(data: MocapData, cible: str) -> str:
    """Ex. 'DANSE_6_force_unity'."""
    slug = unicodedata.normalize("NFKD", cible).encode("ascii", "ignore").decode()
    slug = slug.lower().replace(" ", "_")
    base = Path(data.source).stem
    return f"{base}_{slug}" if slug else base


def chemins_cibles(dossier, nom: str, fmt: str) -> list:
    """Fichiers qui seront écrits (le NPY a un fichier _meta.json en plus)."""
    principal = Path(dossier) / f"{nom}.{fmt}"
    return [principal] + ([principal.with_name(f"{nom}_meta.json")] if fmt == "npy" else [])


def fichiers_existants(dossier, nom: str, fmt: str) -> list:
    return [p for p in chemins_cibles(dossier, nom, fmt) if p.exists()]


def resume_mapping(data: MocapData, profil: MappingProfile) -> str:
    """Effet d'un profil sur ce squelette, en une phrase."""
    r = mapping_report(data, profil)
    if not r["renamed"]:
        return "Aucun os du squelette ne correspond à ce profil."
    fin = (f"{len(r['removed'])} supprimés" if profil.unmapped == "supprimer"
           else f"{len(r['unmapped'])} non mappés (gardés)")
    return f"{len(r['renamed'])} os renommés, {len(r['missing'])} absents du squelette, {fin}"


def preparer(data: MocapData, plan: Plan) -> MocapData:
    """Conversion de repère puis mapping ; renvoie un nouveau MocapData (data inchangé)."""
    out = data
    if plan.repere != data.repere:
        out = convert_axes(out, plan.repere)
        log.info("repère : %s → %s", data.repere.describe(), plan.repere.describe())
    if plan.profil is not None:
        rapport = mapping_report(out, plan.profil)
        out = apply_mapping(out, plan.profil)
        log.info("mapping « %s » : %d os renommés, %d supprimés",
                 plan.profil.name, len(rapport["renamed"]), len(rapport["removed"]))
        if rapport["missing"]:
            log.warning("os du profil absents du squelette : %s", ", ".join(rapport["missing"]))
    return out


def _taille(path: Path) -> str:
    octets = path.stat().st_size
    return f"{octets / 1024:.0f} Ko" if octets < 1024 * 1024 else f"{octets / 1024 / 1024:.1f} Mo"


def exporter(data: MocapData, plan: Plan, dossier, nom: str) -> list:
    """Prépare data selon le plan et l'écrit dans dossier/nom.<format>. Renvoie les fichiers écrits."""
    verifier(plan)
    nom = nom_valide(nom)
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    cible = dossier / f"{nom}.{plan.format}"      # extension déjà là : un nom avec « . » reste intact
    prep = preparer(data, plan)
    if plan.format == "fbx":
        log.info("export FBX : %d joints, %d frames (Blender)…", len(prep.joints), prep.n_frames)
        fichiers = export_fbx(prep, cible, plan.fbx, plan.blender,
                              log=lambda ligne: log.info("blender | %s", ligne))
        for f in fichiers:
            log.log(OK, "%s écrit (%s)", f.name, _taille(f))
        return fichiers
    return export_data(prep, cible, plan.format, plan.opts)
