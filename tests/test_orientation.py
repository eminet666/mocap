"""Test de orientation. Lancer : python tests\\test_orientation.py data\\DANSE_6_force.bvh"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
from scipy.spatial.transform import Rotation

from conversion import PROFILS, convert_axes
from importers import load_mocap
from kinematics import world_positions
from orientation import cap_depart, orienter
from processing import remove_fingers


def ecart(a: float, b: float) -> float:
    """Écart entre deux angles en degrés, modulo 360."""
    return abs((a - b + 180) % 360 - 180)


def main(chemin: str) -> None:
    data = remove_fingers(load_mocap(chemin))
    avant = data.motion.copy()
    c0 = cap_depart(data)

    out = orienter(data)
    assert ecart(cap_depart(out), 0) < 1e-6, (c0, cap_depart(out))
    for cible in (30.0, -120.0, 180.0):
        assert ecart(cap_depart(orienter(data, cible)), cible) < 1e-6, cible

    # tout le corps tourne rigidement autour de la verticale, pivot = racine à la frame 0
    p, q = world_positions(data), world_positions(out)
    p0 = p[0, 0]
    rz = Rotation.from_euler("Z", -c0, degrees=True)
    attendu = p0 + rz.apply((p - p0).reshape(-1, 3)).reshape(p.shape)
    assert np.allclose(q, attendu, atol=1e-6), np.abs(q - attendu).max()
    assert np.allclose(q[0, 0], p[0, 0]), "le danseur a changé d'endroit au départ"

    assert np.allclose(world_positions(orienter(out)), q, atol=1e-6), "pas idempotent"
    assert np.array_equal(data.motion, avant), "la source a été modifiée"
    try:
        orienter(convert_axes(data, PROFILS["Unity"]))
        raise AssertionError("repère non natif accepté")
    except ValueError:
        pass
    print(f"OK : cap de départ {c0:.1f}° ramené à 0° sur {data.n_frames} frames")


if __name__ == "__main__":
    main(sys.argv[1])
