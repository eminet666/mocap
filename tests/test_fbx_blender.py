"""Test de l'export FBX : python tests/test_fbx_blender.py chemin/vers/fichier.bvh [chemin/blender.exe]

Le test exporte un FBX, le relit dans Blender et compare les positions de chaque joint
avec notre propre cinématique. Il est ignoré si Blender est introuvable.
"""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

racine = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(racine))
from conversion import PROFILS, convert_axes  # noqa: E402
from exporters.fbx_blender import (SCRIPTS, blender_version, export_fbx,  # noqa: E402
                                   find_blender, run_script)
from importers import load_mocap  # noqa: E402
from kinematics import world_positions  # noqa: E402
from mapping import apply_mapping, load_profile  # noqa: E402
from model import Repere  # noqa: E402
from processing import remove_fingers, trim  # noqa: E402

exe = find_blender(sys.argv[2] if len(sys.argv) > 2 else None)
if exe is None:
    print("Blender introuvable : test FBX ignoré (installe Blender ou donne son chemin en 2e argument)")
    sys.exit(0)
print("Blender :", blender_version(exe), f"({exe})")

complet = load_mocap(sys.argv[1])
brut = trim(remove_fingers(complet), 0, min(complet.n_frames, 120))
N = brut.n_frames
frames = [0, N // 2, N - 1]
ref = world_positions(brut)                     # positions attendues, repère du fichier


def verifier(data, nom_attendu, tmp, label, options=None):
    """Exporte data en FBX, le relit dans Blender, compare avec les positions de référence."""
    [p] = export_fbx(data, tmp / label, options, blender=exe)
    assert p.suffix == ".fbx" and p.read_bytes().startswith(b"Kaydara FBX Binary")
    lignes = run_script(exe, SCRIPTS / "inspect_fbx.py", {"fbx": str(p), "frames": frames})
    res = json.loads(next(l for l in lignes if l.startswith("MOCAP_INSPECT "))[len("MOCAP_INSPECT "):])
    assert sorted(res["bones"]) == sorted(nom_attendu), (label, res["bones"])
    assert res["frames"] == N, (label, res["frames"], N)
    ecart = 0.0
    for k in frames:
        for i, nom in enumerate(nom_attendu):
            ecart = max(ecart, float(np.abs(np.array(res["heads"][str(k)][nom]) - ref[k, i]).max()))
    assert ecart < 2e-3, (label, ecart)
    print(f"{label} : {len(res['bones'])} os, {res['frames']} frames, fps {res['fps']:.2f}, "
          f"{p.stat().st_size // 1024} Ko, écart de position max {ecart * 1000:.2f} mm")


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    # 1. Repère du fichier
    verifier(brut, brut.names, tmp, "Brut")
    # 2. Repère TouchDesigner (Y haut, main droite) : mêmes positions dans Blender
    verifier(convert_axes(brut, PROFILS["TouchDesigner"]), brut.names, tmp, "TouchDesigner")
    # 3. Repère personnalisé en centimètres : l'échelle est ramenée en mètres
    verifier(convert_axes(brut, Repere("+Z", "-Y", "droite", 100.0)), brut.names, tmp, "Centimètres")
    # 4. Noms Unity Humanoid (profil de mapping) : les os portent les nouveaux noms
    unity = load_profile(racine / "profils_mapping" / "unity_humanoid.json")
    mappe = apply_mapping(brut, unity)
    verifier(mappe, mappe.names, tmp, "Noms Unity")

# 5. Erreurs attendues
for bad in (lambda: export_fbx(convert_axes(brut, PROFILS["Unity"]), "x", blender=exe),
            lambda: export_fbx(brut, "x", blender=Path("inexistant") / "blender.exe")):
    try:
        bad()
    except (ValueError, RuntimeError) as err:
        print("Erreur attendue :", str(err).splitlines()[0])
    else:
        raise AssertionError("erreur attendue")
print("OK")
