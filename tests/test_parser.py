"""Test du parseur : python tests/test_parser.py chemin/vers/fichier.bvh"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from importers import load_mocap  # noqa: E402

d = load_mocap(sys.argv[1])
print(d.summary())
for w in d.warnings:
    print("Avertissement :", w)

names = d.names
assert d.joints[0].name == "Hips" and d.joints[0].parent == -1
assert len(names) == 59, len(names)
assert d.motion.shape[1] == 59 * 6
assert abs(d.fps - 24) < 0.01
assert names[d.joints[names.index("RightHand")].parent] == "RightForeArm"
a, b = d.column_ranges()["Hips"]
print("Hips frame 0 :", d.motion[0, a:b].round(3))
print("OK")
