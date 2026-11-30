"""Test du BVH retraité : python tests/test_bvh_writer.py chemin/vers/fichier.bvh"""
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import numpy as np

racine = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(racine))
from conversion import PROFILS, convert_axes  # noqa: E402
from exporters import export_data  # noqa: E402
from exporters.table import ExportOptions  # noqa: E402
from importers import load_mocap  # noqa: E402
from kinematics import world_positions  # noqa: E402
from mapping import apply_mapping, load_profile  # noqa: E402
from model import Joint  # noqa: E402
from processing import remove_fingers, set_fps, smooth, trim  # noqa: E402


def meme_donnees(a, b, label):
    """Vérifie que b (relu) est identique à a (écrit), à la précision d'écriture."""
    assert a.names == b.names, label
    assert [j.parent for j in a.joints] == [j.parent for j in b.joints], label
    assert [j.channels for j in a.joints] == [j.channels for j in b.joints], label
    for ja, jb in zip(a.joints, b.joints):
        assert np.allclose(ja.offset, jb.offset, atol=1e-6), (label, ja.name)
        if ja.end_offset is not None:
            assert np.allclose(ja.end_offset, jb.end_offset, atol=1e-6), (label, ja.name)
    assert a.n_frames == b.n_frames and abs(a.frame_time - b.frame_time) < 1e-9, label
    assert np.allclose(a.motion, b.motion, atol=1e-6), label
    assert np.allclose(world_positions(a), world_positions(b), atol=1e-5), label


complet = load_mocap(sys.argv[1])
unity = load_profile(racine / "profils_mapping" / "unity_humanoid.json")
traite = smooth(set_fps(trim(remove_fingers(complet), 0, min(complet.n_frames, 19)), 30), 1.5)
cas = {
    "fichier complet (59 joints)": complet,
    "doigts retirés": remove_fingers(complet),
    "recadré + 30 fps + lissé": traite,
    "repère Unreal": convert_axes(remove_fingers(complet), PROFILS["Unreal"]),
    "Unity + noms Unity Humanoid": apply_mapping(convert_axes(remove_fingers(complet), PROFILS["Unity"]), unity),
}

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    # 1. Aller-retour : écrire puis relire donne les mêmes données
    for nom, data in cas.items():
        [p] = export_data(data, tmp / "test", "bvh")
        assert p.name == "test.bvh"
        relu = load_mocap(p)
        meme_donnees(data, relu, nom)
        assert not relu.warnings, relu.warnings
        print(f"Aller-retour OK : {nom} ({len(relu.joints)} joints, {relu.n_frames} frames, {p.stat().st_size // 1024} Ko)")

    # 2. Structure du texte
    d = cas["doigts retirés"]
    [p] = export_data(d, tmp / "texte", "bvh")
    texte = p.read_text(encoding="utf-8")
    assert texte.startswith("HIERARCHY\nROOT Hips\n{")
    assert texte.count("End Site") == 5                       # 2 pieds, tête, 2 mains
    assert f"Frames: {d.n_frames}" in texte and "MOTION" in texte
    relu = load_mocap(p)
    mains = [j for j in relu.joints if j.name.endswith("Hand")]
    assert all(m.end_offset is not None for m in mains)       # extrémité estimée pour les mains
    off = d.joints[d.names.index("RightHand")].offset
    assert np.allclose(mains[0].end_offset if mains[0].name == "RightHand" else mains[1].end_offset,
                       0.5 * np.array(off), atol=1e-6)
    print("Structure : 5 End Site, extrémité des mains = moitié de l'OFFSET")

    # 3. Précision réglable
    [p] = export_data(d, tmp / "court", "bvh", ExportOptions(decimals=2))
    assert len(p.read_text(encoding="utf-8")) < len(texte)
    print("Décimales réglables : fichier plus court avec decimals=2")

# 4. Erreurs attendues
d = cas["doigts retirés"]
espaces = replace(d, joints=[replace(j) for j in d.joints])
espaces.joints[1] = Joint("Right Leg", 0, channels=d.joints[1].channels)
for bad in (lambda: export_data(espaces, "x", "bvh"),
            lambda: export_data(d, "x", "bvh", ExportOptions(decimals=13))):
    try:
        bad()
    except ValueError as err:
        print("Erreur attendue :", err)
    else:
        raise AssertionError("ValueError attendue")
print("OK")
