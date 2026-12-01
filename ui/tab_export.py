"""Onglet Exporter : cible (repère + mapping), format et options, export dans un thread."""
from __future__ import annotations

import os
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from conversion import AXES, PROFILS
from exporters.fbx_blender import find_blender
from exporters.table import ROTATIONS, ExportOptions, fps_of
from export_plan import (FORMATS, Plan, exporter as lancer_export, fichiers_existants,
                         nom_par_defaut, nom_valide, resume_mapping, verifier)
from mapping import load_profiles
from model import Repere
from state import Session, finger_names
from ui.tab_process import _nombre
from ui.theme import COULEURS
from ui.worker import run_async

RACINE = Path(__file__).resolve().parents[1]
DOSSIER_PROFILS = RACINE / "profils_mapping"
DOSSIER_EXPORTS = RACINE / "exports"
AUCUN, PERSO = "(aucun)", "Personnalisé"
# Blocs d'options visibles selon le format
VISIBLES = {"csv": ("rot", "dec", "excel"), "json": ("rot", "dec"), "npy": ("rot", "dec"),
            "bvh": ("dec",), "fbx": ("fbx",)}


class ExportTab(ttk.Frame):
    """Exporte session.courant (traité s'il existe, sinon source) vers une cible et un format."""

    def __init__(self, master, session: Session, log):
        super().__init__(master)
        self.session, self.log = session, log
        self.busy, self.profils, self.nom_auto = False, {}, True
        self.dernier_dossier: Path | None = None
        sv, bv = tk.StringVar, tk.BooleanVar
        self.v_cible, self.v_profil, self.v_format = sv(value="Unity"), sv(value=AUCUN), sv(value="csv")
        self.v_haut, self.v_avant, self.v_main, self.v_echelle = sv(), sv(), sv(), sv()
        self.v_rot, self.v_monde, self.v_dec, self.v_excel = sv(value=ROTATIONS[0]), bv(), sv(value="6"), bv()
        self.v_blender, self.v_dossier = sv(), sv(value=str(DOSSIER_EXPORTS))
        self.v_nom = sv()

        colonnes = ttk.Frame(self)
        colonnes.pack(fill="x", padx=12, pady=(12, 6))
        cible = self._panneau(colonnes, "Cible", side="left", padx=(0, 8))
        self._combo(cible, "Cible", self.v_cible, [*PROFILS, PERSO], self._cible_changee)
        self.combos_repere = [self._combo(cible, "Axe haut", self.v_haut, list(AXES)),
                              self._combo(cible, "Axe avant", self.v_avant, list(AXES)),
                              self._combo(cible, "Main du repère", self.v_main, ["droite", "gauche"])]
        self.e_echelle = self._champ(cible, "Unités / mètre", self.v_echelle)
        ligne = self._combo(cible, "Mapping d'os", self.v_profil, [AUCUN], self._maj_mapping)
        self.combo_profil = ligne
        ttk.Button(ligne.master, text="↻", width=3, command=self._charger_profils).pack(side="left", padx=4)
        self.l_mapping = ttk.Label(cible, text="", style="PanneauDiscret.TLabel", wraplength=300,
                                   justify="left")
        self.l_mapping.pack(anchor="w", pady=(4, 0))

        fmt = self._panneau(colonnes, "Format", side="left", padx=(8, 0))
        self._combo(fmt, "Format", self.v_format, [f.upper() for f in FORMATS], self._format_change)
        self.blocs = {}
        zone = ttk.Frame(fmt, style="Panneau.TFrame")
        zone.pack(fill="x", pady=(6, 0))
        self.blocs["rot"] = self._bloc(zone)
        self._combo(self.blocs["rot"], "Rotations", self.v_rot, list(ROTATIONS))
        ttk.Checkbutton(self.blocs["rot"], text="Ajouter les positions monde", variable=self.v_monde,
                        style="Panneau.TCheckbutton").pack(anchor="w", pady=2)
        self.blocs["dec"] = self._bloc(zone)
        self._champ(self.blocs["dec"], "Décimales", self.v_dec)
        self.blocs["excel"] = self._bloc(zone)
        ttk.Checkbutton(self.blocs["excel"], text="Excel français (colonnes « ; », décimale « , »)",
                        variable=self.v_excel, style="Panneau.TCheckbutton").pack(anchor="w", pady=2)
        self.blocs["fbx"] = self._bloc(zone)
        self._champ(self.blocs["fbx"], "blender.exe", self.v_blender, largeur=28)
        ttk.Button(self.blocs["fbx"], text="Parcourir…", command=self._choisir_blender).pack(anchor="w")
        self.l_blender = ttk.Label(self.blocs["fbx"], text="", style="PanneauDiscret.TLabel",
                                   wraplength=300, justify="left")
        self.l_blender.pack(anchor="w", pady=(4, 0))

        bas = self._panneau(self, "Destination", fill="x", padx=12, pady=(6, 6))
        d = ttk.Frame(bas, style="Panneau.TFrame")
        d.pack(fill="x", pady=2)
        ttk.Label(d, text="Dossier", style="PanneauDiscret.TLabel", width=14).pack(side="left")
        ttk.Entry(d, textvariable=self.v_dossier).pack(side="left", fill="x", expand=True)
        ttk.Button(d, text="Parcourir…", command=self._choisir_dossier).pack(side="left", padx=(8, 0))
        n = ttk.Frame(bas, style="Panneau.TFrame")
        n.pack(fill="x", pady=2)
        ttk.Label(n, text="Nom du fichier", style="PanneauDiscret.TLabel", width=14).pack(side="left")
        entree = ttk.Entry(n, textvariable=self.v_nom)
        entree.pack(side="left", fill="x", expand=True)
        entree.bind("<Key>", lambda e: setattr(self, "nom_auto", False))
        actions = ttk.Frame(bas, style="Panneau.TFrame")
        actions.pack(fill="x", pady=(10, 0))
        self.b_export = ttk.Button(actions, text="Exporter", style="Accent.TButton", command=self.lancer)
        self.b_export.pack(side="left")
        self.b_ouvrir = ttk.Button(actions, text="Ouvrir le dossier", command=self.ouvrir_dossier)
        self.b_ouvrir.pack(side="left", padx=8)
        self.b_ouvrir.state(["disabled"])

        self.info = ttk.Label(self, text="", style="Discret.TLabel", wraplength=1000, justify="left")
        self.info.pack(anchor="w", padx=14)
        self.alerte = ttk.Label(self, text="", foreground=COULEURS["avert"], wraplength=1000)
        self.alerte.pack(anchor="w", padx=14, pady=(2, 0))

        self._charger_profils()
        self._cible_changee()
        self._format_change()
        session.subscribe(self._source_changee)
        session.subscribe_traite(self._maj_donnees)
        self._source_changee()

    # ------------------------------------------------------------ widgets

    def _panneau(self, parent, titre, **pack) -> ttk.Frame:
        cadre = ttk.Frame(parent, style="Panneau.TFrame", padding=14)
        cadre.pack(**({"fill": "both", "expand": True} | pack))
        ttk.Label(cadre, text=titre, style="Titre.TLabel", background=COULEURS["panneau"]
                  ).pack(anchor="w", pady=(0, 6))
        return cadre

    def _bloc(self, parent) -> ttk.Frame:
        return ttk.Frame(parent, style="Panneau.TFrame")

    def _ligne(self, parent, libelle) -> ttk.Frame:
        ligne = ttk.Frame(parent, style="Panneau.TFrame")
        ligne.pack(fill="x", pady=2)
        ttk.Label(ligne, text=libelle, style="PanneauDiscret.TLabel", width=14).pack(side="left")
        return ligne

    def _combo(self, parent, libelle, var, valeurs, commande=None) -> ttk.Combobox:
        combo = ttk.Combobox(self._ligne(parent, libelle), textvariable=var, values=valeurs,
                             state="readonly", width=18)
        combo.pack(side="left")
        if commande:
            combo.bind("<<ComboboxSelected>>", lambda e: commande())
        return combo

    def _champ(self, parent, libelle, var, largeur: int = 10) -> ttk.Entry:
        entree = ttk.Entry(self._ligne(parent, libelle), textvariable=var, width=largeur)
        entree.pack(side="left")
        return entree

    # ------------------------------------------------------------ réglages

    def _charger_profils(self) -> None:
        """(Re)lit profils_mapping\\*.json (les profils sont éditables à la main)."""
        self.profils, erreurs = (load_profiles(DOSSIER_PROFILS) if DOSSIER_PROFILS.is_dir()
                                 else ({}, [f"Dossier introuvable : {DOSSIER_PROFILS}"]))
        for e in erreurs:
            self.log("avert", f"Profil de mapping ignoré : {e}")
        self.combo_profil["values"] = [AUCUN, *self.profils]
        if self.v_profil.get() not in self.combo_profil["values"]:
            self.v_profil.set(AUCUN)
        self._maj_mapping()

    def _cible_changee(self) -> None:
        cible = self.v_cible.get()
        if cible in PROFILS:
            r = PROFILS[cible]
            self.v_haut.set(r.up), self.v_avant.set(r.forward), self.v_main.set(r.handedness)
            self.v_echelle.set(f"{r.scale:g}")
        perso = cible == PERSO
        for c in self.combos_repere:
            c.configure(state="readonly" if perso else "disabled")
        self.e_echelle.configure(state="normal" if perso else "disabled")
        self._nom_defaut()

    def _format_change(self) -> None:
        fmt = self.v_format.get().lower()
        for bloc in self.blocs.values():
            bloc.pack_forget()
        for cle in ("rot", "dec", "excel", "fbx"):
            if cle in VISIBLES[fmt]:
                self.blocs[cle].pack(fill="x")
        if fmt == "fbx":
            if self.v_main.get() == "gauche":           # FBX : main droite exigée, Blender gère les axes
                self.v_cible.set("Brut")
                self._cible_changee()
                self.log("info", "FBX : cible passée à « Brut » (repère main droite requis).")
            exe = find_blender(self.v_blender.get().strip() or None)
            self.l_blender.configure(text=f"Blender détecté : {exe}" if exe else
                                     "Blender introuvable : indique le chemin de blender.exe.")

    def _maj_mapping(self) -> None:
        profil, data = self.profils.get(self.v_profil.get()), self.session.courant
        self.l_mapping.configure(text=resume_mapping(data, profil) if profil and data else "")

    def _nom_defaut(self) -> None:
        data = self.session.courant
        if data is not None and self.nom_auto:
            self.v_nom.set(nom_par_defaut(data, self.v_cible.get()))

    def _choisir_dossier(self) -> None:
        dossier = filedialog.askdirectory(title="Dossier d'export", initialdir=self.v_dossier.get() or None)
        if dossier:
            self.v_dossier.set(dossier)

    def _choisir_blender(self) -> None:
        chemin = filedialog.askopenfilename(title="Choisir blender.exe",
                                            filetypes=[("Blender", "blender.exe"), ("Tous", "*.*")])
        if chemin:
            self.v_blender.set(chemin)
            self._format_change()

    # ------------------------------------------------------------ session

    def _source_changee(self) -> None:
        self.nom_auto = True
        self._maj_donnees()

    def _maj_donnees(self) -> None:
        data = self.session.courant
        self._nom_defaut()
        self._maj_mapping()
        if data is None:
            self.info.configure(text="Charge un fichier dans l'onglet Charger.")
            self.alerte.configure(text="")
            self.b_export.state(["disabled"])
            return
        self.b_export.state(["!disabled"] if not self.busy else ["disabled"])
        quoi = "traité" if self.session.traite is not None else "source (non traitée)"
        self.info.configure(text=f"À exporter : {quoi} — {len(data.joints)} joints, {data.n_frames} frames, "
                                 f"{fps_of(data):g} fps, repère {data.repere.describe()}")
        doigts = len(finger_names(data))
        self.alerte.configure(text=f"⚠ {doigts} joints de doigts (inexploitables) : applique « Supprimer les "
                                   f"doigts » dans l'onglet Traiter avant d'exporter." if doigts else "")

    # ------------------------------------------------------------ export

    def _plan(self) -> Plan:
        """Lit les champs. Lève ValueError si une saisie est invalide."""
        fmt = self.v_format.get().lower()
        repere = Repere(self.v_haut.get(), self.v_avant.get(), self.v_main.get(),
                        _nombre(self.v_echelle.get(), "Unités / mètre"))
        excel = fmt == "csv" and self.v_excel.get()
        opts = ExportOptions(rotation=self.v_rot.get(), world_positions=self.v_monde.get(),
                             delimiter=";" if excel else ",", decimal="," if excel else ".",
                             decimals=_nombre(self.v_dec.get(), "Décimales", True))
        return Plan(fmt, repere, self.profils.get(self.v_profil.get()), opts,
                    blender=self.v_blender.get().strip() or None)

    def lancer(self) -> None:
        """Vérifie, confirme l'écrasement, puis exporte dans un thread."""
        data = self.session.courant
        if self.busy or data is None:
            return
        try:
            plan = self._plan()
            verifier(plan)
            nom = nom_valide(self.v_nom.get())
        except ValueError as err:
            self.log("erreur", str(err))
            return
        dossier = Path(self.v_dossier.get().strip() or DOSSIER_EXPORTS)
        existants = fichiers_existants(dossier, nom, plan.format)
        if existants and not messagebox.askyesno(
                "Remplacer ?", "Ces fichiers existent déjà :\n" + "\n".join(p.name for p in existants)
                               + "\n\nLes remplacer ?"):
            return
        self.busy = True
        self.b_export.state(["disabled"])
        self.log("info", f"Export {plan.format.upper()} vers {dossier}…")
        run_async(self, lambda: lancer_export(data, plan, dossier, nom),
                  done=lambda f: self._fait(f, dossier), error=self._echec)

    def _fait(self, fichiers: list, dossier: Path) -> None:
        self.busy = False
        self.b_export.state(["!disabled"])
        self.dernier_dossier = dossier
        self.b_ouvrir.state(["!disabled"])
        self.log("ok", f"Export terminé : {len(fichiers)} fichier(s) dans {dossier}")

    def _echec(self, err: Exception) -> None:
        self.busy = False
        self.b_export.state(["!disabled"])
        self.log("erreur", f"Export impossible : {err}")

    def ouvrir_dossier(self) -> None:
        if self.dernier_dossier and hasattr(os, "startfile"):
            os.startfile(str(self.dernier_dossier))
