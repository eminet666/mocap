"""Tâches longues dans un thread : l'interface reste réactive, le résultat revient au thread Tkinter."""
from __future__ import annotations

import queue
import threading
import tkinter as tk


def run_async(widget: tk.Misc, task, done=None, error=None, interval: int = 50) -> None:
    """Exécute task() dans un thread, puis appelle done(résultat) ou error(exception) dans Tkinter.

    Sans error, l'exception est relancée dans Tkinter (elle apparaît alors dans le Journal).
    """
    results: queue.Queue = queue.Queue()

    def work():
        try:
            results.put((True, task()))
        except Exception as err:  # noqa: BLE001
            results.put((False, err))

    def watch():
        try:
            ok, value = results.get_nowait()
        except queue.Empty:
            try:
                widget.after(interval, watch)
            except tk.TclError:             # fenêtre fermée entre-temps
                pass
            return
        if ok:
            if done:
                done(value)
        elif error:
            error(value)
        else:
            raise value

    threading.Thread(target=work, daemon=True).start()
    watch()
