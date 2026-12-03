"""Onglet Traiter : réglages des traitements, application dans un thread, aperçu superposé."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from exporters.table import fps_of
from pipeline import Reglages, decalage, decrire, executer
from processing import remove_fingers
from state import Session
from ui.preview import PreviewPanel
from ui.theme import COULEURS
from ui.worker import run_async


def _nombre(texte, nom: str, entier: bool = False):
    """Lit un nombre saisi (virgule ou point). Lève ValueError avec un message clair."""
    try:
        v = float(str(texte).strip().replace(",", "."))
    except ValueError:
        raise ValueError(f"{nom} : nombre invalide") from None
    if entier:
        if v != int(v):
            raise ValueError(f"{nom} : entier attendu")
        return int(v)
    return v


class ProcessTab(ttk.Frame):
    """Traitements optionnels sur la source ; le résultat est mis dans session.traite."""

    def __init__(self, master, session: Session, log):
        super().__init__(master)
        self.session, self.log = session, log
        self.busy = False
        self.v_recadre = tk.BooleanVar(value=False)
        self.v_debut, self.v_fin = tk.StringVar(value="0"), tk.StringVar(value="")
        self.v_orient, self.v_cap = tk.BooleanVar(value=False), tk.StringVar(value="0")
        self.v_doigts = tk.BooleanVar(value=True)
        self.v_fps_on, self.v_fps = tk.BooleanVar(value=False), tk.StringVar(value="")
        self.v_liss_on, self.v_liss = tk.BooleanVar(value=False), tk.StringVar(value="0.10")

        g = ttk.Frame(self, style="Panneau.TFrame", padding=14)
        g.pack(side="left", fill="y", padx=(12, 8), pady=12)
        ttk.Label(g, text="Traitements", style="Titre.TLabel", background=COULEURS["panneau"]
                  ).pack(anchor="w", pady=(0, 6))

        self._case(g, "Recadrage (frames)", self.v_recadre)
        self._champ(g, "Début", self.v_debut, (0, 10**6), 1)
        self._champ(g, "Fin (exclue)", self.v_fin, (1, 10**6), 1)

        self._case(g, "Orienter le départ vers l'avant", self.v_orient, haut=10)
        self._champ(g, "Cap voulu (°)", self.v_cap, (-180, 180), 5)

        self._case(g, "Supprimer les doigts (mains gardées)", self.v_doigts, haut=10)
        ttk.Label(g, text="Autres os à supprimer (avec leurs enfants) :",
                  style="PanneauDiscret.TLabel").pack(anchor="w", pady=(6, 2))
        cadre = ttk.Frame(g, style="Panneau.TFrame")
        cadre.pack(fill="x")
        self.liste = tk.Listbox(cadre, selectmode="extended", height=6, exportselection=False,
                                bg=COULEURS["panneau2"], fg=COULEURS["texte"], bd=0,
                                highlightthickness=0, activestyle="none",
                                selectbackground=COULEURS["violet"], selectforeground="#ffffff")
        scroll = ttk.Scrollbar(cadre, command=self.liste.yview)
        self.liste.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.liste.pack(side="left", fill="x", expand=True)

        self._case(g, "Changer le fps", self.v_fps_on, haut=10)
        self._champ(g, "FPS", self.v_fps, (1, 240), 1)
        self._case(g, "Lissage gaussien", self.v_liss_on, haut=10)
        self._champ(g, "Écart-type (s)", self.v_liss, (0, 2), 0.05, fmt="%.2f")

        boutons = ttk.Frame(g, style="Panneau.TFrame")
        boutons.pack(fill="x", pady=(14, 6))
        self.b_appliquer = ttk.Button(boutons, text="Appliquer", style="Accent.TButton",
                                      command=self.appliquer)
        self.b_appliquer.pack(side="left")
        ttk.Button(boutons, text="Réinitialiser", command=self.reinitialiser
                   ).pack(side="left", padx=8)
        self.resultat = ttk.Label(g, text="", style="Valeur.TLabel", wraplength=280, justify="left")
        self.resultat.pack(anchor="w", pady=(4, 0))

        self.apercu = PreviewPanel(self)
        self.apercu.pack(side="left", fill="both", expand=True, padx=(0, 12), pady=12)

        session.subscribe(self._source_changee)
        session.subscribe_traite(self._maj_apercu)
        self._source_changee()

    # ------------------------------------------------------------ widgets

    def _case(self, parent, texte, var, haut: int = 0) -> None:
        ttk.Checkbutton(parent, text=texte, variable=var, style="Panneau.TCheckbutton"
                        ).pack(anchor="w", pady=(haut, 0))

    def _champ(self, parent, libelle, var, bornes, pas, fmt=None) -> None:
        ligne = ttk.Frame(parent, style="Panneau.TFrame")
        ligne.pack(fill="x", pady=2)
        ttk.Label(ligne, text=libelle, style="PanneauDiscret.TLabel", width=14).pack(side="left")
        options = {"format": fmt} if fmt else {}
        ttk.Spinbox(ligne, from_=bornes[0], to=bornes[1], increment=pas, textvariable=var,
                    width=8, **options).pack(side="left")

    # ------------------------------------------------------------ session

    def _source_changee(self) -> None:
        """Nouvelle source : réinitialise les champs et la liste d'os."""
        data = self.session.source
        self.liste.delete(0, "end")
        if data is not None:
            for nom in remove_fingers(data).names[1:]:          # corps sans la racine
                self.liste.insert("end", nom)
            self.v_debut.set("0")
            self.v_fin.set(str(data.n_frames))
            self.v_fps.set(f"{fps_of(data):g}")
        self._maj_apercu()

    def _maj_apercu(self) -> None:
        src, out = self.session.source, self.session.traite
        if src is None:
            self.apercu.set_data(None)
            self.resultat.configure(text="Charge un fichier dans l'onglet Charger.")
        elif out is None:
            self.apercu.set_data(src)
            self.resultat.configure(text="Aucun traitement appliqué (aperçu de la source).")
        else:
            self.apercu.set_data(out, reference=src, decalage=self.session.decalage)
            self.resultat.configure(
                text=f"Résultat : {len(out.joints)} joints, {out.n_frames} frames, "
                     f"{fps_of(out):g} fps, {out.duration:.1f} s\n"
                     f"Gris = source, couleur = résultat.")

    # ------------------------------------------------------------ actions

    def _reglages(self) -> Reglages:
        """Lit les champs. Lève ValueError si une saisie est invalide."""
        recadre = self.v_recadre.get()
        debut = _nombre(self.v_debut.get(), "Début", True) if recadre else 0
        fin = _nombre(self.v_fin.get(), "Fin", True) if recadre else None
        orient = self.v_orient.get()
        cap = _nombre(self.v_cap.get(), "Cap voulu") if orient else 0.0
        fps = _nombre(self.v_fps.get(), "FPS") if self.v_fps_on.get() else None
        liss = _nombre(self.v_liss.get(), "Écart-type") if self.v_liss_on.get() else 0.0
        noms = tuple(self.liste.get(i) for i in self.liste.curselection())
        return Reglages(recadrer=recadre, debut=debut, fin=fin, orienter=orient, cap=cap,
                        doigts=self.v_doigts.get(),
                        os=noms, fps=fps, lissage_s=liss)

    def appliquer(self) -> None:
        """Applique les traitements cochés dans un thread."""
        src = self.session.source
        if self.busy:
            return
        if src is None:
            self.log("avert", "Charge d'abord un fichier.")
            return
        try:
            r = self._reglages()
        except ValueError as err:
            self.log("erreur", str(err))
            return
        etapes = decrire(r)
        if not etapes:
            self.log("avert", "Aucun traitement activé.")
            return
        self.busy = True
        self.b_appliquer.state(["disabled"])
        self.log("info", "Traitement : " + " → ".join(etapes) + "…")
        run_async(self, lambda: executer(src, r),
                  done=lambda out: self._fait(src, out, r), error=self._echec)

    def _fait(self, src, out, r: Reglages) -> None:
        self.busy = False
        self.b_appliquer.state(["!disabled"])
        self.session.set_traite(out, decalage(src, r))
        self.log("ok", f"Traitement terminé : {len(src.joints)} → {len(out.joints)} joints, "
                       f"{src.n_frames} → {out.n_frames} frames, {fps_of(out):g} fps")

    def _echec(self, err: Exception) -> None:
        self.busy = False
        self.b_appliquer.state(["!disabled"])
        self.log("erreur", f"Traitement impossible : {err}")

    def reinitialiser(self) -> None:
        """Abandonne le résultat : l'export reviendra à la source."""
        if self.session.traite is not None:
            self.session.set_traite(None)
            self.log("info", "Traitements réinitialisés (retour à la source).")
