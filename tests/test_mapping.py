"""Test du mapping : python tests/test_mapping.py chemin/vers/fichier.bvh"""
import sys
import tempfile
from pathlib import Path

import numpy as np

racine = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(racine))
from importers import load_mocap  # noqa: E402
from mapping import MappingProfile, apply_mapping, load_profile, load_profiles, mapping_report  # noqa: E402
from processing import remove_fingers  # noqa: E402

complet = load_mocap(sys.argv[1])
s = remove_fingers(complet)

# 1. Chargement des profils fournis
profils, erreurs = load_profiles(racine / "profils_mapping")
assert not erreurs, erreurs
assert {"Unity Humanoid", "Unreal Mannequin", "Rig custom (modèle)"} <= set(profils)
print("Profils chargés :", ", ".join(sorted(profils)))

# 2. Unity Humanoid
unity = profils["Unity Humanoid"]
u = apply_mapping(s, unity)
rep = mapping_report(s, unity)
assert len(u.joints) == 21 and rep["missing"] == [] and rep["unmapped"] == ["Neck1"]
assert {"RightUpperLeg", "LeftLowerArm", "Chest", "UpperChest", "Neck1"} <= set(u.names)
assert np.array_equal(u.motion, s.motion)                                  # mouvement intact
assert [j.parent for j in u.joints] == [j.parent for j in s.joints]        # hiérarchie intacte
assert "RightUpLeg" in s.names                                             # original inchangé
print("Unity Humanoid :", len(rep["renamed"]), "joints renommés, non mappés :", rep["unmapped"])

# 3. Unreal Mannequin
r = apply_mapping(s, profils["Unreal Mannequin"])
assert {"pelvis", "spine_03", "neck_02", "clavicle_l", "thigh_r", "hand_l"} <= set(r.names)
assert mapping_report(s, profils["Unreal Mannequin"])["unmapped"] == []
print("Unreal Mannequin :", len(r.joints), "joints renommés, aucun non mappé")

# 4. Rig custom (modèle) = noms inchangés
assert apply_mapping(s, profils["Rig custom (modèle)"]).names == s.names

# 5. Squelette complet (avec doigts) : garder / supprimer
g = apply_mapping(complet, unity)
assert len(g.joints) == 59 and "RightHandThumb1" in g.names
sup = MappingProfile("test", unity.bones, "supprimer")
rep = mapping_report(complet, sup)
n = apply_mapping(complet, sup)
assert len(n.joints) == 21 and rep["kept"] == ["Neck1"] and len(rep["removed"]) == 38
print("Politique 'supprimer' : 59 ->", len(n.joints), "joints ; conservé car parent :", rep["kept"])

# 6. Erreurs attendues
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "ok.json").write_text('{"nom": "ok", "os": {"Hips": "pelvis"}}', encoding="utf-8")
    (tmp / "casse.json").write_text("{", encoding="utf-8")
    (tmp / "doubles.json").write_text('{"os": {"Hips": "a", "Spine": "a"}}', encoding="utf-8")
    (tmp / "politique.json").write_text('{"non_mappes": "x", "os": {"Hips": "a"}}', encoding="utf-8")
    (tmp / "vide.json").write_text('{"os": {}}', encoding="utf-8")
    ok, erreurs = load_profiles(tmp)
    assert list(ok) == ["ok"] and len(erreurs) == 4
    for e in erreurs:
        print("Erreur attendue :", e)
for bad in (lambda: apply_mapping(s, MappingProfile("x", {"Inconnu": "A"})),
            lambda: apply_mapping(s, MappingProfile("x", {"Hips": "Spine"}))):
    try:
        bad()
    except ValueError as err:
        print("Erreur attendue :", err)
    else:
        raise AssertionError("ValueError attendue")
print("OK")
