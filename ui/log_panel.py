"""Onglet Journal : sortie colorée, utilisable depuis n'importe quel thread."""
from __future__ import annotations

import queue
import time
import tkinter as tk
from tkinter import ttk

from ui.theme import COULEURS

NIVEAUX = {"info": ("INFO ", "bleu"), "ok": ("OK   ", "ok"),
           "avert": ("AVERT", "avert"), "erreur": ("ERREUR", "erreur")}


class LogPanel(ttk.Frame):
    """Journal en lecture seule. log(niveau, message) peut être appelé depuis un thread."""

    def __init__(self, master):
        super().__init__(master)
        barre = ttk.Frame(self)
        barre.pack(fill="x", padx=12, pady=(12, 6))
        ttk.Label(barre, text="Journal", style="Titre.TLabel").pack(side="left")
        ttk.Button(barre, text="Effacer", command=self.clear).pack(side="right")
        ttk.Button(barre, text="Copier", command=self.copy).pack(side="right", padx=6)

        zone = ttk.Frame(self)
        zone.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.text = tk.Text(zone, wrap="word", state="disabled", relief="flat", padx=12, pady=10,
                            borderwidth=0, highlightthickness=0,
                            bg=COULEURS["panneau"], fg=COULEURS["texte"], font=("Consolas", 10),
                            insertbackground=COULEURS["texte"], selectbackground=COULEURS["violet"])
        scroll = ttk.Scrollbar(zone, command=self.text.yview)
        self.text.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)

        self.text.tag_configure("heure", foreground=COULEURS["discret"])
        for nom, (_, couleur) in NIVEAUX.items():
            self.text.tag_configure(nom, foreground=COULEURS[couleur])
        self._queue: queue.Queue = queue.Queue()
        self._listeners: list = []
        self._drain()

    def subscribe(self, callback) -> None:
        """callback(niveau, message) est appelé (thread Tkinter) pour chaque ligne affichée."""
        self._listeners.append(callback)

    def log(self, niveau: str, message: str) -> None:
        """Ajoute une ligne (niveau : info, ok, avert ou erreur). Utilisable depuis un thread."""
        self._queue.put((time.strftime("%H:%M:%S"), niveau if niveau in NIVEAUX else "info", message))

    def info(self, message: str) -> None:
        self.log("info", message)

    def ok(self, message: str) -> None:
        self.log("ok", message)

    def avert(self, message: str) -> None:
        self.log("avert", message)

    def erreur(self, message: str) -> None:
        self.log("erreur", message)

    def _drain(self) -> None:
        """Écrit les messages en attente (appelé régulièrement par Tkinter)."""
        while True:
            try:
                heure, niveau, message = self._queue.get_nowait()
            except queue.Empty:
                break
            etiquette = NIVEAUX[niveau][0]
            self.text.configure(state="normal")
            self.text.insert("end", f"[{heure}] ", "heure")
            self.text.insert("end", f"{etiquette} ", niveau)
            self.text.insert("end", message.replace("\n", "\n" + " " * 18) + "\n")
            self.text.configure(state="disabled")
            self.text.see("end")
            for callback in list(self._listeners):
                callback(niveau, message)
        try:
            self.after(100, self._drain)
        except tk.TclError:                 # fenêtre fermée
            pass

    def content(self) -> str:
        return self.text.get("1.0", "end")

    def clear(self) -> None:
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")

    def copy(self) -> None:
        self.clipboard_clear()
        self.clipboard_append(self.content())
