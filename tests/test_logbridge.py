"""Test de logbridge. Lancer : python tests\\test_logbridge.py"""
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import logbridge


def main() -> None:
    recu = []
    logbridge.install(lambda niveau, msg: recu.append((niveau, msg)))
    logbridge.install(lambda niveau, msg: recu.append((niveau, msg)))     # pas de doublon
    log = logging.getLogger("mocap.pipeline")
    log.info("a %d", 1)
    log.warning("b")
    log.log(logbridge.OK, "c")
    log.error("d")
    logging.getLogger("mocap.export").debug("masqué")
    logging.getLogger("autre").error("ignoré")                            # hors du logger « mocap »
    assert recu == [("info", "[pipeline] a 1"), ("avert", "[pipeline] b"),
                    ("ok", "[pipeline] c"), ("erreur", "[pipeline] d")], recu
    print("OK : logbridge")


if __name__ == "__main__":
    main()
