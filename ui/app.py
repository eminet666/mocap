"""Fenêtre principale : onglets Charger / Traiter / Exporter / Journal."""
from __future__ import annotations

import tkinter as tk
import traceback
from tkinter import ttk

from state import Session
from ui.log_panel import LogPanel
from ui.tab_load import LoadTab
from ui.theme import apply_theme


class _Bientot(ttk.Frame):
    """Onglet pas encore développé."""

    def __init__(self, master, titre: str):
        super().__init__(master)
        ttk.Label(self, text=titre, style="Titre.TLabel").pack(pady=(40, 6))
        ttk.Label(self, text="Cet onglet sera ajouté à une prochaine étape.",
                  style="Discret.TLabel").pack()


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
        self.charger = LoadTab(self.notebook, self.session, self.journal.log)
        self.notebook.add(self.charger, text="Charger")
        self.notebook.add(_Bientot(self.notebook, "Traiter"), text="Traiter")
        self.notebook.add(_Bientot(self.notebook, "Exporter"), text="Exporter")
        self.notebook.add(self.journal, text="Journal")

        self.statut = tk.StringVar(value="Aucun fichier chargé")
        ttk.Label(self, textvariable=self.statut, style="Discret.TLabel", anchor="w"
                  ).pack(fill="x", padx=14, pady=(0, 8))
        self.session.subscribe(self._maj_statut)
        self.journal.info("Application prête. Charge un fichier .bvh pour commencer.")

    def _maj_statut(self) -> None:
        d = self.session.source
        if d is not None:
            self.statut.set(f"{self.session.path.name} — {len(d.joints)} joints, "
                            f"{d.n_frames} frames, {d.duration:.1f} s")

    def report_callback_exception(self, exc, val, tb) -> None:
        """Les erreurs imprévues de l'interface vont dans le Journal au lieu de la console seule."""
        self.journal.erreur("Erreur interne : " + "".join(traceback.format_exception_only(exc, val)).strip())
        traceback.print_exception(exc, val, tb)
