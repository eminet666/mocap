"""Fenêtre principale : onglets Charger / Traiter / Exporter / Journal."""
from __future__ import annotations

import tkinter as tk
import traceback
from tkinter import ttk

import logbridge
from state import Session
from ui.log_panel import NIVEAUX, LogPanel
from ui.tab_export import ExportTab
from ui.tab_load import LoadTab
from ui.tab_process import ProcessTab
from ui.theme import COULEURS, apply_theme


class App(tk.Tk):
    """Application Mocap Tool."""

    def __init__(self):
        super().__init__()
        self.title("Mocap Tool")
        self.geometry("1100x700")
        self.minsize(900, 560)
        apply_theme(self)
        self.session = Session()

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=(10, 4))
        self.journal = LogPanel(self.notebook)
        logbridge.install(self.journal.log)             # les modules de logique écrivent dans le Journal
        self.charger = LoadTab(self.notebook, self.session, self.journal.log)
        self.traiter = ProcessTab(self.notebook, self.session, self.journal.log)
        self.exporter = ExportTab(self.notebook, self.session, self.journal.log)
        self.notebook.add(self.charger, text="Charger")
        self.notebook.add(self.traiter, text="Traiter")
        self.notebook.add(self.exporter, text="Exporter")
        self.notebook.add(self.journal, text="Journal")

        # Barre du bas : fichier chargé (gauche), dernier message du Journal (droite, cliquable)
        bas = ttk.Frame(self)
        bas.pack(fill="x", padx=14, pady=(0, 8))
        self.statut = tk.StringVar(value="Aucun fichier chargé")
        ttk.Label(bas, textvariable=self.statut, style="Discret.TLabel", anchor="w").pack(side="left")
        self.dernier = tk.Label(bas, text="", bg=COULEURS["fond"], fg=COULEURS["discret"],
                                font=("Segoe UI", 10), anchor="e", cursor="hand2")
        self.dernier.pack(side="right", fill="x", expand=True, padx=(20, 0))
        self.dernier.bind("<Button-1>", lambda e: self.notebook.select(self.journal))
        self.journal.subscribe(self._dernier_message)

        self.session.subscribe(self._maj_statut)
        self.journal.info("Application prête. Charge un fichier .bvh pour commencer.")

    def _dernier_message(self, niveau: str, message: str) -> None:
        """Affiche la dernière ligne du Journal dans la barre du bas, dans sa couleur."""
        ligne = message.splitlines()[0] if message else ""
        if len(ligne) > 110:
            ligne = ligne[:107] + "…"
        self.dernier.configure(text=ligne, fg=COULEURS[NIVEAUX[niveau][1]])

    def _maj_statut(self) -> None:
        d = self.session.source
        if d is not None:
            self.statut.set(f"{self.session.path.name} — {len(d.joints)} joints, "
                            f"{d.n_frames} frames, {d.duration:.1f} s")

    def report_callback_exception(self, exc, val, tb) -> None:
        """Les erreurs imprévues de l'interface vont dans le Journal au lieu de la console seule."""
        self.journal.erreur("Erreur interne : " + "".join(traceback.format_exception_only(exc, val)).strip())
        traceback.print_exception(exc, val, tb)
