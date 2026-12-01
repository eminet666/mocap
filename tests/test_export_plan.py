"""Test de export_plan. Lancer : python tests\\test_export_plan.py data\\DANSE_6_force.bvh"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from conversion import PROFILS
from exporters.fbx_blender import find_blender
from exporters.table import ExportOptions
from export_plan import (Plan, exporter, fichiers_existants, nom_par_defaut, nom_valide,
                         preparer, resume_mapping, verifier)
from importers import load_mocap
from mapping import MappingProfile
from model import Repere
from processing import remove_fingers


def attend_erreur(fonction, *args) -> None:
    try:
        fonction(*args)
    except ValueError:
        return
    raise AssertionError(f"ValueError attendue : {fonction.__name__}{args}")


def main(chemin: str) -> None:
    data = remove_fingers(load_mocap(chemin))

    # verifier / nom_valide
    verifier(Plan("csv", PROFILS["Unity"]))
    attend_erreur(verifier, Plan("fbx", PROFILS["Unity"]))
    attend_erreur(verifier, Plan("fbx", PROFILS["Unreal"]))
    attend_erreur(verifier, Plan("csv", Repere("+Z", "+Z")))
    attend_erreur(verifier, Plan("xyz"))
    attend_erreur(nom_valide, "a/b")
    attend_erreur(nom_valide, "  ")
    assert nom_valide(" v1.2 ") == "v1.2"
    assert nom_par_defaut(data, "Personnalisé").endswith("_personnalise")

    # repère : Brut = identique, Unity : Z->Y, Unreal : Z conservé et ×100
    assert preparer(data, Plan("csv", data.repere)) is data
    unity = preparer(data, Plan("csv", PROFILS["Unity"]))
    assert unity.repere == PROFILS["Unity"] and np.allclose(unity.motion[:, 1], data.motion[:, 2])
    unreal = preparer(data, Plan("csv", PROFILS["Unreal"]))
    assert np.allclose(unreal.motion[:, 2], 100 * data.motion[:, 2])

    # mapping : renommage seul, ou suppression des non mappés
    prof = MappingProfile("t", {"Hips": "pelvis", "Spine": "spine_01"})
    out = preparer(data, Plan("csv", data.repere, prof))
    assert "pelvis" in out.names and "Hips" not in out.names and len(out.joints) == len(data.joints)
    assert np.array_equal(out.motion, data.motion)
    prof2 = MappingProfile("t2", {"Hips": "root", "RightUpLeg": "thigh_r"}, "supprimer")
    assert preparer(data, Plan("csv", data.repere, prof2)).names == ["root", "thigh_r"]
    assert "2 os renommés" in resume_mapping(data, prof2)

    # écriture réelle
    with tempfile.TemporaryDirectory() as tmp:
        for fmt in ("csv", "json", "npy", "bvh"):
            fichiers = exporter(data, Plan(fmt, PROFILS["Unity"], prof), tmp, "essai.v2")
            assert all(Path(f).is_file() for f in fichiers), fmt
            assert Path(fichiers[0]).name == f"essai.v2.{fmt}", fichiers[0]
        assert len(fichiers_existants(tmp, "essai.v2", "npy")) == 2
        entete = Path(tmp, "essai.v2.csv").read_text(encoding="utf-8").splitlines()[0]
        assert entete.startswith("frame,time,") and "pelvis_Xposition" in entete, entete[:80]
        fr = Plan("csv", data.repere, None, ExportOptions(delimiter=";", decimal=","))
        exporter(data, fr, tmp, "excel")
        assert Path(tmp, "excel.csv").read_text(encoding="utf-8").startswith("frame;time;")
        relu = load_mocap(str(Path(tmp, "essai.v2.bvh")))
        assert relu.n_frames == data.n_frames and "pelvis" in relu.names
        if find_blender():
            f = exporter(data, Plan("fbx", data.repere), tmp, "essai_fbx")
            assert Path(f[0]).is_file()
            print("FBX : OK")
        else:
            print("FBX : ignoré (Blender introuvable)")
    print(f"OK : export_plan sur {data.n_frames} frames")


if __name__ == "__main__":
    main(sys.argv[1])
