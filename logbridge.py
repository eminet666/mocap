"""Pont entre le module standard `logging` et le Journal (logique pure, sans Tkinter).

Les modules de logique écrivent avec logging.getLogger("mocap.<module>") ;
install() redirige tout vers une fonction callback(niveau, message), par ex. LogPanel.log.
"""
from __future__ import annotations

import logging

OK = 25                         # niveau « succès », entre INFO (20) et WARNING (30)
logging.addLevelName(OK, "OK")
RACINE = "mocap"


def niveau_journal(levelno: int) -> str:
    """Niveau logging -> niveau du Journal : info, ok, avert ou erreur."""
    if levelno >= logging.ERROR:
        return "erreur"
    if levelno >= logging.WARNING:
        return "avert"
    return "ok" if levelno == OK else "info"


class JournalHandler(logging.Handler):
    """Envoie chaque message au callback (appelable depuis n'importe quel thread)."""

    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def emit(self, record: logging.LogRecord) -> None:
        try:
            module = record.name.rsplit(".", 1)[-1]
            self.callback(niveau_journal(record.levelno), f"[{module}] {record.getMessage()}")
        except Exception:  # noqa: BLE001
            self.handleError(record)


def install(callback, level: int = logging.INFO) -> logging.Logger:
    """Branche le Journal sur le logger « mocap » (sans doublon si appelé plusieurs fois)."""
    logger = logging.getLogger(RACINE)
    for h in list(logger.handlers):
        if isinstance(h, JournalHandler):
            logger.removeHandler(h)
    logger.setLevel(level)
    logger.propagate = False
    logger.addHandler(JournalHandler(callback))
    return logger
