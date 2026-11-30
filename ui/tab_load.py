"""Onglet Charger : choisir un fichier, l'inspecter, voir la hiérarchie, prévisualiser."""
from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from exporters.table import fps_of
from importers import load_mocap
from state import Session, finger_names, inspection, supported_formats
from ui.preview import PreviewPanel
from ui.theme import COULEURS
from ui.worker import run_async


class LoadTab(ttk.Frame):
    """Chargement d'un fichier de mocap dans un thread, puis affichage de ses caractéristiques."""

    def __init__(self, master, session: Session, log):
        super().__init__(master)
        self.session, self.log = session, log
        self.busy = False
        self.valeurs: dict = {}                 # libellé -> étiquette affichant la valeur

        haut = ttk.Frame(self)
        haut.pack(fill="x", padx=12, pady=(12, 6))
        self.bouton = ttk.Button(haut, text="Parcourir…", style="Accent.TButton", command=self.browse)
        self.bouton.pack(side="left")
        self.chemin = ttk.Label(haut, text="Aucun fichier chargé", style="Discret.TLabel")
        self.chemin.pack(side="left", padx=14)
        formats = ", ".join(supported_formats())
        ttk.Label(haut, text=f"Formats : {formats}", style="Discret.TLabel").pack(side="right")

        corps = ttk.Frame(self)
        corps.pack(fill="x", padx=12, pady=(6, 6))
        self.infos = ttk.Frame(corps, style="Panneau.TFrame", padding=16)
        self.infos.pack(side="left", fill="y", padx=(0, 12))
        ttk.Label(self.infos, text="Inspection", style="Titre.TLabel", background=COULEURS["panneau"]
                  ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))

        arbre = ttk.Frame(corps)
        arbre.pack(side="left", fill="both", expand=True)
        self.arbre = ttk.Treeview(arbre, columns=("canaux",), selectmode="browse", height=7)
        self.arbre.heading("#0", text="Joint (hiérarchie)", anchor="w")
        self.arbre.heading("canaux", text="Canaux")
        self.arbre.column("#0", width=300)
        self.arbre.column("canaux", width=70, anchor="center")
        self.arbre.tag_configure("doigt", foreground=COULEURS["discret"])
        scroll = ttk.Scrollbar(arbre, command=self.arbre.yview)
        self.arbre.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.arbre.pack(side="left", fill="both", expand=True)

        self.apercu = PreviewPanel(self)
        self.apercu.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        self.session.subscribe(self.refresh)
        self.refresh()

    # ----------------------------------------------------------- chargement

    def browse(self) -> None:
        """Ouvre le sélecteur de fichier puis charge le fichier choisi."""
        motifs = " ".join(f"*{e}" for e in supported_formats())
        chemin = filedialog.askopenfilename(
            title="Choisir un fichier de motion capture",
            filetypes=[("Motion capture", motifs), ("Tous les fichiers", "*.*")])
        if chemin:
            self.load(chemin)

    def load(self, chemin) -> None:
        """Charge un fichier dans un thread (l'interface reste utilisable)."""
        if self.busy:
            return
        self.busy = True
        self.bouton.state(["disabled"])
        nom = Path(chemin).name
        self.log("info", f"Chargement de {nom}…")
        run_async(self, lambda: load_mocap(chemin),
                  done=lambda data: self._loaded(data, chemin),
                  error=lambda err: self._failed(nom, err))

    def _loaded(self, data, chemin) -> None:
        self.busy = False
        self.bouton.state(["!disabled"])
        self.session.set_source(data, chemin)
        self.log("ok", f"Chargé : {len(data.joints)} joints, {data.n_frames} frames à "
                       f"{fps_of(data):g} fps ({data.duration:.1f} s)")
        for avertissement in data.warnings:
            self.log("avert", avertissement)

    def _failed(self, nom: str, err: Exception) -> None:
        self.busy = False
        self.bouton.state(["!disabled"])
        self.log("erreur", f"Impossible de charger {nom} : {err}")

    # ------------------------------------------------------------- affichage

    def refresh(self) -> None:
        """Met à jour l'inspection, l'arbre des joints et l'aperçu d'après la session."""
        for w in self.infos.grid_slaves():
            if int(w.grid_info()["row"]) > 0:
                w.destroy()
        self.valeurs.clear()
        self.arbre.delete(*self.arbre.get_children())
        data = self.session.source
        self.apercu.set_data(data)
        if data is None:
            self.chemin.configure(text="Aucun fichier chargé")
            ttk.Label(self.infos, text="Charge un fichier pour voir ses caractéristiques.",
                      style="PanneauDiscret.TLabel").grid(row=1, column=0, columnspan=2, sticky="w")
            return
        self.chemin.configure(text=str(self.session.path))
        for i, (libelle, valeur) in enumerate(inspection(data), start=1):
            ttk.Label(self.infos, text=libelle, style="PanneauDiscret.TLabel"
                      ).grid(row=i, column=0, sticky="nw", padx=(0, 14), pady=3)
            etiquette = ttk.Label(self.infos, text=valeur, style="Valeur.TLabel", wraplength=300)
            etiquette.grid(row=i, column=1, sticky="nw", pady=3)
            self.valeurs[libelle] = etiquette
        doigts = finger_names(data)
        for i, joint in enumerate(data.joints):
            self.arbre.insert(str(joint.parent) if joint.parent >= 0 else "", "end", iid=str(i),
                              text=joint.name, values=(len(joint.channels),), open=True,
                              tags=("doigt",) if joint.name in doigts else ())
