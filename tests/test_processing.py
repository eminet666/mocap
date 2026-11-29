"""Test des traitements : python tests/test_processing.py chemin/vers/fichier.bvh"""
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from importers import load_mocap  # noqa: E402
from model import Joint, MocapData  # noqa: E402
from processing import remove_fingers, remove_joints, set_fps, smooth, trim  # noqa: E402

CORPS = ["Hips", "RightUpLeg", "RightLeg", "RightFoot", "LeftUpLeg", "LeftLeg",
         "LeftFoot", "Spine", "Spine1", "Spine2", "Neck", "Neck1", "Head",
         "RightShoulder", "RightArm", "RightForeArm", "RightHand",
         "LeftShoulder", "LeftArm", "LeftForeArm", "LeftHand"]
ROT = ["Xrotation", "Yrotation", "Zrotation"]

d = load_mocap(sys.argv[1])
N = d.n_frames

# 1. Suppression des doigts : 59 -> 21 joints, mains conservées
s = remove_fingers(d)
assert s.names == CORPS, s.names
assert s.motion.shape == (N, 21 * 6)
assert s.names[s.joints[s.names.index("LeftHand")].parent] == "LeftForeArm"
a, b = d.column_ranges()["LeftHand"]
c, e = s.column_ranges()["LeftHand"]
assert np.array_equal(d.motion[:, a:b], s.motion[:, c:e])   # valeurs intactes
assert len(d.joints) == 59                                   # original inchangé
print("Doigts supprimés :", len(d.joints), "->", len(s.joints), "joints")

# 2. Suppression d'un joint avec ses descendants
h = remove_joints(s, ["RightArm"])
assert "RightForeArm" not in h.names and "RightHand" not in h.names
assert "LeftHand" in h.names
print("RightArm supprimé :", len(s.joints), "->", len(h.joints), "joints")

# 3. Erreurs attendues
for bad in (lambda: remove_joints(s, ["Hips"]), lambda: remove_joints(s, ["Nimporte"]),
            lambda: trim(s, 5, 5), lambda: trim(s, 0, N + 1),
            lambda: set_fps(s, 0), lambda: smooth(s, -1)):
    try:
        bad()
    except ValueError as err:
        print("Erreur attendue :", err)
    else:
        raise AssertionError("ValueError attendue")

# 4. Recadrage
t = trim(s, 10, 19)
assert t.n_frames == 9 and np.array_equal(t.motion[0], s.motion[10])
print("Recadrage 10-19 :", t.n_frames, "frames")


def ecart_rotation(m1, m2, cols):
    """Écart angulaire max (degrés) entre deux séries de rotations Euler XYZ."""
    r1 = Rotation.from_euler("XYZ", m1[:, cols], degrees=True)
    r2 = Rotation.from_euler("XYZ", m2[:, cols], degrees=True)
    return np.degrees((r1 * r2.inv()).magnitude()).max()


hips = list(range(3, 6))
pos = [c for c, lab in enumerate(s.labels()) if lab.endswith("position")]

# 5. Changement de fps
assert set_fps(s, 24).n_frames == N
for fps, n_attendu in ((48, (N - 1) * 2 + 1), (12, (N - 1) // 2 + 1),
                       (30, int(np.floor((N - 1) * 30 / 24 + 1e-6)) + 1)):
    r = set_fps(s, fps)
    assert r.n_frames == n_attendu, (fps, r.n_frames, n_attendu)
    assert abs(r.fps - fps) < 0.01
    assert abs(r.duration - n_attendu / fps) < n_attendu * 1e-6   # frame_time arrondi à 6 décimales
    print(f"fps 24 -> {fps} : {s.n_frames} -> {r.n_frames} frames")
r48, r12 = set_fps(s, 48), set_fps(s, 12)
assert np.allclose(r48.motion[::2][:, pos], s.motion[:, pos])           # positions exactes
assert ecart_rotation(r48.motion[::2], s.motion, hips) < 1e-6           # rotations exactes
assert np.allclose(r12.motion[:, pos], s.motion[::2][:len(r12.motion)][:, pos])
assert N == s.n_frames and s.fps > 23.99                                # original inchangé

# 6. Slerp : 170 -> -170 passe par 180, pas par 0
j = Joint("Hips", -1, channels=ROT)
syn = MocapData([j], np.array([[0, 0, 170.0], [0, 0, -170.0]]), 1 / 24)
mid = set_fps(syn, 48).motion[1, 2]
assert abs(abs(mid) - 180) < 1e-6, mid
print("Slerp 170 -> -170 : milieu =", round(mid, 3))

# 7. Lissage (dans l'espace des rotations)
def rugosite(m):
    """Somme des variations d'accélération des rotations (quaternions alignés)."""
    tot = 0.0
    for k in range(len(s.joints)):
        q = Rotation.from_euler("XYZ", m[:, 6 * k + 3:6 * k + 6], degrees=True).as_quat()
        q *= np.concatenate([[1.0], np.cumprod(np.where(np.einsum("ij,ij->i", q[1:], q[:-1]) < 0, -1.0, 1.0))])[:, None]
        tot += np.linalg.norm(np.diff(q, n=2, axis=0), axis=1).sum()
    return tot


assert np.array_equal(smooth(s, 0).motion, s.motion)
assert ecart_rotation(smooth(s, 0.1).motion, s.motion, hips) < 1e-6     # sigma minuscule = identité
sm = smooth(s, 2)
assert sm.motion.shape == s.motion.shape and np.isfinite(sm.motion).all()
assert rugosite(sm.motion) < rugosite(s.motion)
print("Lissage sigma=2 : rugosité", round(rugosite(s.motion), 3), "->", round(rugosite(sm.motion), 3))
syn2 = MocapData([j], np.array([[0, 0, z] for z in (178, -179, -176, -173.0)]), 1 / 24)
assert (np.abs(smooth(syn2, 1).motion[:, 2]) > 150).all()    # pas de saut vers 0
print("Lissage au passage ±180 : OK")
print("OK")
