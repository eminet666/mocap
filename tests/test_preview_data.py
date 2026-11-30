"""Test de preview_data. Lancer : python tests\\test_preview_data.py data\\DANSE_6_force.bvh"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from importers import load_mocap
from preview_data import Squelette, channel_curves, curve_choices
from processing import remove_fingers


def main(chemin: str) -> None:
    data = remove_fingers(load_mocap(chemin))
    sq, n = Squelette(data), data.n_frames
    assert sq.pos.shape == (n, len(data.joints), 3)
    assert len(sq.a) == len(data.joints) - 1
    assert np.allclose(sq.pos[:, 0], data.motion[:, :3]), "racine != canaux de position"
    for k in (0, n // 2, n - 1):                      # longueur d'os = norme de l'OFFSET
        for a, b in zip(sq.a, sq.b):
            d = np.linalg.norm(sq.pos[k, b] - sq.pos[k, a])
            assert abs(d - np.linalg.norm(data.joints[b].offset)) < 1e-6, data.names[b]
    assert sq.segments(0).shape == (len(sq.a), 2, 3)
    root = data.names[0]
    assert curve_choices(data)[0].startswith(root) and len(curve_choices(data)) == len(data.joints) + 1
    for choix in (root, root + " [position]", "Spine"):
        assert len(channel_curves(data, choix)) == 3, choix
    assert np.allclose(channel_curves(data, root + " [position]")[0][1], data.motion[:, 0])
    for suivre in (True, False):                      # tout le squelette tient dans le cube
        c, h = sq.box(n // 2, suivre)
        assert np.all(np.abs(sq.pos[n // 2] - c) <= h + 1e-9), f"suivre={suivre}"
    print(f"OK : {len(data.joints)} joints, {n} frames, étendue Z {sq.lo[2]:.2f}..{sq.hi[2]:.2f} m")


if __name__ == "__main__":
    main(sys.argv[1])
