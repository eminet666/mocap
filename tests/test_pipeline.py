"""Test de pipeline. Lancer : python tests\\test_pipeline.py data\\DANSE_6_force.bvh"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from importers import load_mocap
from orientation import cap_depart
from pipeline import Reglages, decalage, decrire, executer
from processing import remove_fingers


def main(chemin: str) -> None:
    src = load_mocap(chemin)
    avant = src.motion.copy()
    corps = remove_fingers(src)
    n = src.n_frames

    # 1. réglages par défaut : seulement les doigts
    out = executer(src, Reglages())
    assert out.names == corps.names and out.n_frames == n
    assert decrire(Reglages()) == ["suppression des doigts"]
    assert decrire(Reglages(doigts=False)) == []

    # 2. recadrage : la frame 0 du résultat = frame 100 de la source
    r = Reglages(recadrer=True, debut=100, fin=300)
    out = executer(src, r)
    assert out.n_frames == 200 and np.allclose(out.motion[0], corps.motion[100])
    assert abs(decalage(src, r) - 100 * src.frame_time) < 1e-12
    assert decalage(src, Reglages()) == 0.0

    # 3. fps : durée conservée, nouveau nombre de frames
    out = executer(src, Reglages(fps=12))
    assert abs(out.fps - 12) < 0.01 and abs(out.duration - src.duration) < 0.2, out.duration

    # 4. lissage : le mouvement de la racine devient plus doux
    out = executer(src, Reglages(lissage_s=0.1))
    brut, lisse = (np.abs(np.diff(d.motion[:, :3], axis=0)).sum() for d in (corps, out))
    assert lisse < brut, (lisse, brut)

    # 5. os supprimés avec leurs descendants
    out = executer(src, Reglages(os=("RightArm",)))
    assert len(out.joints) == len(corps.joints) - 3
    assert not {"RightArm", "RightForeArm", "RightHand"} & set(out.names) and "LeftArm" in out.names

    # 5b. orientation du départ : après recadrage, c'est la nouvelle frame 0 qui est orientée
    out = executer(src, Reglages(recadrer=True, debut=100, fin=300, orienter=True, cap=0.0))
    assert abs((cap_depart(out) + 180) % 360 - 180) < 1e-6 and out.n_frames == 200
    assert "orientation du départ (cap 0°)" in decrire(Reglages(orienter=True))

    # 6. tout ensemble + erreurs + source intacte
    out = executer(src, Reglages(recadrer=True, debut=100, fin=300, os=("LeftArm",), fps=12, lissage_s=0.1))
    assert abs(out.fps - 12) < 0.01 and len(out.joints) == len(corps.joints) - 3
    try:
        executer(src, Reglages(recadrer=True, debut=300, fin=100))
        raise AssertionError("intervalle invalide accepté")
    except ValueError:
        pass
    assert np.array_equal(src.motion, avant), "la source a été modifiée"
    print(f"OK : pipeline sur {n} frames ; étapes : {' | '.join(decrire(Reglages(recadrer=True, debut=1, fin=9, fps=12, lissage_s=0.1)))}")


if __name__ == "__main__":
    main(sys.argv[1])
