"""Test des conversions : python tests/test_conversion.py chemin/vers/fichier.bvh"""
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from conversion import PROFILS, change_matrix, convert_axes  # noqa: E402
from importers import load_mocap  # noqa: E402
from kinematics import joint_channels, world_positions  # noqa: E402
from model import REPERE_FICHIER, Repere  # noqa: E402
from processing import remove_fingers  # noqa: E402

s = remove_fingers(load_mocap(sys.argv[1]))
print(s.summary().splitlines()[-1])

# 1. Cinématique directe : les pieds restent près du sol (valide l'ordre Euler)
w = world_positions(s)
pieds = [s.names.index("RightFoot"), s.names.index("LeftFoot")]
hauteur = w[:, pieds, 2]
print(f"Hauteur des pieds : de {hauteur.min():.3f} m à {hauteur.max():.3f} m")
assert hauteur.min() > -0.2 and hauteur.max() < 1.2

# 2. Directions : droite / haut / avant du fichier vers chaque profil
droite, haut, avant = np.array([-1, 0, 0]), np.array([0, 0, 1]), np.array([0, -1, 0])
attendu = {"Unity": ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
           "Unreal": ((0, 1, 0), (0, 0, 1), (1, 0, 0)),
           "TouchDesigner": ((1, 0, 0), (0, 1, 0), (0, 0, -1)),
           "Brut": ((-1, 0, 0), (0, 0, 1), (0, -1, 0))}
for nom, (r, u, f) in attendu.items():
    M, k = change_matrix(REPERE_FICHIER, PROFILS[nom])
    for src, dst in ((droite, r), (haut, u), (avant, f)):
        assert np.allclose(k * (M @ src), np.array(dst) * PROFILS[nom].scale), nom
print("Directions droite/haut/avant : OK pour", ", ".join(attendu))

# 3. Erreurs attendues
for bad in (Repere("+Y", "+Y"), Repere("+Y", "-Y"), Repere("+Q", "+Z"),
            Repere("+Y", "+Z", "milieu"), Repere("+Y", "+Z", "gauche", 0)):
    try:
        convert_axes(s, bad)
    except ValueError as err:
        print("Erreur attendue :", err)
    else:
        raise AssertionError("ValueError attendue")

# 4. La conversion donne les mêmes positions monde que la cinématique du fichier
for nom in ("Unity", "Unreal", "TouchDesigner"):
    c = convert_axes(s, PROFILS[nom])
    M, k = change_matrix(REPERE_FICHIER, PROFILS[nom])
    assert c.repere == PROFILS[nom]
    assert np.allclose(world_positions(c), k * (w @ M.T), atol=1e-6 * k)
    print(f"{nom} : positions monde cohérentes ({c.repere.describe()})")
assert s.repere == REPERE_FICHIER                        # original inchangé

# 5. Racine frame 0 vers Unity : (x, y, z) -> (-x, z, -y)
u = convert_axes(s, PROFILS["Unity"])
x, y, z = s.motion[0, :3]
assert np.allclose(u.motion[0, :3], [-x, z, -y])
print("Racine frame 0 : fichier", s.motion[0, :3].round(3), "-> Unity", u.motion[0, :3].round(3))

# 6. Aller-retour Unreal puis retour au repère du fichier
back = convert_axes(convert_axes(s, PROFILS["Unreal"]), REPERE_FICHIER)
assert back.repere == REPERE_FICHIER
assert np.allclose(world_positions(back), w, atol=1e-9)
assert np.allclose(back.joints[1].offset, s.joints[1].offset)
for info in joint_channels(s):
    r0 = Rotation.from_euler(info["order"], s.motion[:, info["rot"]], degrees=True)
    r1 = Rotation.from_euler(info["order"], back.motion[:, info["rot"]], degrees=True)
    assert np.degrees((r0 * r1.inv()).magnitude()).max() < 1e-6
print("Aller-retour Unreal -> fichier : OK")
print("OK")
