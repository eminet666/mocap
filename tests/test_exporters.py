"""Test des exports : python tests/test_exporters.py chemin/vers/fichier.bvh"""
import csv
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

racine = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(racine))
from conversion import PROFILS, convert_axes  # noqa: E402
from exporters import export_data  # noqa: E402
from exporters.table import ExportOptions, build_arrays, to_table  # noqa: E402
from importers import load_mocap  # noqa: E402
from mapping import apply_mapping, load_profile  # noqa: E402
from processing import remove_fingers  # noqa: E402

# Chaîne complète : doigts retirés -> repère Unity -> noms Unity Humanoid
s = remove_fingers(load_mocap(sys.argv[1]))
unity = load_profile(racine / "profils_mapping" / "unity_humanoid.json")
c = apply_mapping(convert_axes(s, PROFILS["Unity"]), unity)
N = c.n_frames


def lire_csv(path, delimiter=",", decimal="."):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f, delimiter=delimiter))
    return rows[0], np.array([[float(x.replace(decimal, ".")) for x in r] for r in rows[1:]])


def ecart(r0, r1):
    return np.degrees((r0 * r1.inv()).magnitude()).max()


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    _, ref = to_table(c, build_arrays(c, ExportOptions()), ExportOptions())

    # 1. CSV Euler
    [p] = export_data(c, tmp / "euler", "csv")
    cols_e, vals_e = lire_csv(p)
    assert p.name == "euler.csv"
    assert cols_e[:5] == ["frame", "time", "Hips_Xposition", "Hips_Yposition", "Hips_Zposition"]
    assert len(cols_e) == 2 + 3 + 21 * 3 and vals_e.shape == (N, len(cols_e))
    assert "RightUpperLeg_Xrotation" in cols_e and "Neck1_Zrotation" in cols_e
    assert np.allclose(vals_e[:, 2:], ref, atol=1e-6)
    assert np.array_equal(vals_e[:, 0], np.arange(N)) and abs(vals_e[-1, 1] - (N - 1) / 24) < 1e-5
    print(f"CSV Euler : {N} lignes, {len(cols_e)} colonnes, racine frame 0 = {vals_e[0, 2:5]}")

    # 2. CSV quaternions
    [p] = export_data(c, tmp / "quat", "csv", ExportOptions(rotation="quaternion"))
    cols_q, vals_q = lire_csv(p)
    assert len(cols_q) == 2 + 3 + 21 * 4 and "Hips_qw" in cols_q
    k = cols_q.index("Hips_qx")
    q = vals_q[:, k:k + 4]
    assert np.allclose(np.linalg.norm(q, axis=1), 1, atol=1e-5)
    assert (np.einsum("ij,ij->i", q[1:], q[:-1]) > 0).all()                 # pas de saut de signe
    a = c.column_ranges()["Hips"][0] + 3
    assert ecart(Rotation.from_euler("XYZ", c.motion[:, a:a + 3], degrees=True),
                 Rotation.from_quat(q)) < 1e-3                             # même rotation que l'Euler
    print(f"CSV quaternions : {len(cols_q)} colonnes, norme 1, signes continus")

    # 3. CSV pour Excel français (; et virgule décimale)
    [p] = export_data(c, tmp / "excel", "csv", ExportOptions(delimiter=";", decimal=","))
    ligne = p.read_text(encoding="utf-8").splitlines()[1]
    assert ";" in ligne and "," in ligne and "." not in ligne
    cols_x, vals_x = lire_csv(p, ";", ",")
    assert cols_x == cols_e and np.allclose(vals_x, vals_e, atol=1e-6)
    print("CSV Excel FR : séparateur ';' et virgule décimale OK")

    # 4. Positions monde
    [p] = export_data(c, tmp / "monde", "csv", ExportOptions(world_positions=True))
    cols_w, vals_w = lire_csv(p)
    assert len(cols_w) == len(cols_e) + 21 * 3
    w = cols_w.index("Hips_wx")
    assert np.allclose(vals_w[:, w:w + 3], vals_w[:, 2:5], atol=1e-6)      # monde de la racine = sa position
    print("Positions monde :", len(cols_w) - len(cols_e), "colonnes ajoutées")

    # 5. JSON
    [p] = export_data(c, tmp / "mouv", "json")
    doc = json.loads(p.read_text(encoding="utf-8"))
    m = doc["meta"]
    assert m["frames"] == N and m["fps"] == 24.0 and m["rotation"] == "euler"
    assert m["repere"] == {"haut": "+Y", "avant": "+Z", "main": "gauche", "echelle": 1.0}
    par = {j["nom"]: j["parent"] for j in doc["squelette"]}
    assert len(par) == 21 and par["Hips"] is None
    assert par["RightUpperLeg"] == "Hips" and par["Head"] == "Neck1"
    assert len(doc["frames"]) == N and abs(doc["frames"][-1]["t"] - (N - 1) / 24) < 1e-5
    assert len(doc["frames"][0]["rotations"]) == 21 and len(doc["frames"][0]["rotations"][0]) == 3
    assert doc["joints_rotation"][0] == "Hips" and doc["axes_rotation"][0] == "XYZ"
    assert np.allclose(doc["frames"][0]["racine"], vals_e[0, 2:5], atol=1e-6)
    [pq] = export_data(c, tmp / "mouvq", "json", ExportOptions(rotation="quaternion"))
    dq = json.loads(pq.read_text(encoding="utf-8"))
    assert len(dq["frames"][0]["rotations"][0]) == 4 and dq["axes_rotation"][0] == "xyzw"
    print(f"JSON : {len(doc['squelette'])} joints, {N} frames, {p.stat().st_size // 1024} Ko")

    # 6. NPY + _meta.json
    paths = export_data(c, tmp / "mouv", "npy")
    arr = np.load(paths[0])
    meta = json.loads(paths[1].read_text(encoding="utf-8"))
    assert [x.name for x in paths] == ["mouv.npy", "mouv_meta.json"]
    assert arr.shape == (N, 66) and meta["forme"] == [N, 66] and meta["colonnes"] == cols_e[2:]
    assert np.allclose(arr, ref)
    print(f"NPY : forme {arr.shape}, {paths[0].stat().st_size // 1024} Ko, + {paths[1].name}")

# 7. Erreurs attendues
for bad in (lambda: build_arrays(c, ExportOptions(rotation="matrice")),
            lambda: export_data(c, "x", "csv", ExportOptions(delimiter=",", decimal=",")),
            lambda: export_data(c, "x", "csv", ExportOptions(decimals=-1)),
            lambda: export_data(c, "x", "xls")):
    try:
        bad()
    except ValueError as err:
        print("Erreur attendue :", err)
    else:
        raise AssertionError("ValueError attendue")
print("OK")
