"""Prévisualisation : squelette 3D + courbes d'un joint, curseur de frame, lecture.

Mode comparaison : set_data(resultat, reference=source, decalage=s) superpose la source en gris.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from mpl_toolkits.mplot3d.art3d import Line3DCollection

from preview_data import POS, Squelette, channel_curves, curve_choices
from processing import remove_fingers
from ui.theme import COULEURS

FOND, PANNEAU, BORDURE = COULEURS["fond"], COULEURS["panneau"], COULEURS["bordure"]
TEXTE, DISCRET = COULEURS["texte"], COULEURS["discret"]
VIOLET, BLEU = COULEURS["violet"], COULEURS["bleu"]
TEINTES = [VIOLET, BLEU, "#f472b6"]      # un canal par couleur (X, Y, Z)


class PreviewPanel(ttk.Frame):
    """Aperçu d'un MocapData : set_data(data) pour afficher, set_data(None) pour vider."""

    def __init__(self, master):
        super().__init__(master)
        self.data = self.ref = None     # MocapData reçu / MocapData de référence (source)
        self.decalage = 0.0             # temps source (s) de la frame 0 de data
        self.vue = self.vref = None     # versions affichées (avec ou sans doigts)
        self.sq: Squelette | None = None
        self.sref: Squelette | None = None
        self.os_ref = None
        self.cache: dict = {}           # doigts(bool) -> (vue, sq, vref, sref)
        self.frame = -1
        self.playing = False
        self._job = None
        self.suivre = tk.BooleanVar(value=True)
        self.doigts = tk.BooleanVar(value=False)
        self.choix = tk.StringVar()

        haut = ttk.Frame(self)
        haut.pack(fill="x", pady=(0, 4))
        self.bouton = ttk.Button(haut, text="▶ Lire", width=9, command=self.toggle_play)
        self.bouton.pack(side="left")
        self.echelle = ttk.Scale(haut, from_=0, to=1, command=self._on_slide)
        self.echelle.pack(side="left", fill="x", expand=True, padx=10)
        self.info = ttk.Label(haut, text="", style="Discret.TLabel", width=24)
        self.info.pack(side="left")

        opts = ttk.Frame(self)
        opts.pack(fill="x", pady=(0, 4))
        ttk.Checkbutton(opts, text="Suivre le bassin", variable=self.suivre,
                        command=lambda: self._box(self.frame)).pack(side="left")
        ttk.Checkbutton(opts, text="Doigts", variable=self.doigts,
                        command=self._rebuild).pack(side="left", padx=12)
        ttk.Label(opts, text="Courbes :", style="Discret.TLabel").pack(side="left", padx=(12, 4))
        self.combo = ttk.Combobox(opts, textvariable=self.choix, state="readonly", width=24)
        self.combo.pack(side="left")
        self.combo.bind("<<ComboboxSelected>>", lambda e: self._courbes())

        self.fig = Figure(figsize=(8, 3.6), facecolor=FOND)
        self.fig.subplots_adjust(left=0.05, right=0.98, bottom=0.14, top=0.97, wspace=0.12)
        self.ax3 = self.fig.add_subplot(1, 2, 1, projection="3d")
        self.axc = self.fig.add_subplot(1, 2, 2)
        self.canvas = FigureCanvasTkAgg(self.fig, master=self)
        self.canvas.get_tk_widget().configure(bg=FOND, highlightthickness=0)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self._vide()

    # ------------------------------------------------------------ données

    def set_data(self, data, reference=None, decalage: float = 0.0) -> None:
        """Affiche un mouvement (None = vide). reference : mouvement de comparaison, en gris."""
        self.stop()
        self.data, self.ref, self.decalage = data, reference, decalage
        self.cache, self.frame = {}, -1
        self.sq = self.sref = self.vue = self.vref = self.os_ref = None
        if data is None:
            self._vide()
        else:
            self._rebuild()

    def _rebuild(self) -> None:
        """Recalcule les squelettes (avec ou sans doigts) et redessine tout."""
        if self.data is None:
            return
        self.stop()
        cle = self.doigts.get()
        if cle not in self.cache:
            vue = self.data if cle else remove_fingers(self.data)
            vref = None
            if self.ref is not None:
                vref = self.ref if cle else remove_fingers(self.ref)
            self.cache[cle] = (vue, Squelette(vue), vref, Squelette(vref) if vref else None)
        self.vue, self.sq, self.vref, self.sref = self.cache[cle]
        choix = curve_choices(self.vue)
        self.combo["values"] = choix
        if self.choix.get() not in choix:
            self.choix.set(choix[1])
        self.echelle.configure(to=max(1, self.vue.n_frames - 1))
        f = min(max(self.frame, 0), self.vue.n_frames - 1)
        self.frame = -1
        self._scene()
        self._courbes()
        self.show(f)

    # ------------------------------------------------------------ dessin

    def _style3d(self) -> None:
        ax = self.ax3
        ax.set_facecolor(PANNEAU)
        for a in (ax.xaxis, ax.yaxis, ax.zaxis):
            a.set_pane_color((0, 0, 0, 0))
            a.label.set_color(DISCRET)
        ax.set_xlabel("X"), ax.set_ylabel("Y"), ax.set_zlabel("Z")
        ax.tick_params(colors=DISCRET, labelsize=7)
        ax.set_box_aspect((1, 1, 1))
        ax.view_init(elev=12, azim=-90)      # caméra côté -Y : face au danseur

    def _style2d(self) -> None:
        ax = self.axc
        ax.set_facecolor(PANNEAU)
        ax.tick_params(colors=DISCRET, labelsize=8)
        for s in ax.spines.values():
            s.set_color(BORDURE)
        ax.grid(color=BORDURE, alpha=0.8)

    def _vide(self) -> None:
        self.ax3.clear(), self.axc.clear()
        self._style3d(), self._style2d()
        self.info.configure(text="")
        self.canvas.draw_idle()

    def _scene(self) -> None:
        """(Re)crée les objets 3D : source en gris (dessous), os et articulations."""
        self.ax3.clear()
        self._style3d()
        if self.sref is not None:
            self.os_ref = Line3DCollection(self.sref.segments(0), colors=DISCRET,
                                           linewidths=1.2, alpha=0.7)
            self.ax3.add_collection3d(self.os_ref)
        self.os = Line3DCollection(self.sq.segments(0), colors=VIOLET, linewidths=2)
        self.ax3.add_collection3d(self.os)
        (self.pts,) = self.ax3.plot([], [], [], "o", color=BLEU, ms=3)

    def _courbes(self) -> None:
        ax = self.axc
        ax.clear()
        self._style2d()
        t = np.arange(self.vue.n_frames) * self.vue.frame_time
        if self.vref is not None:                       # source : gris pointillé, alignée en temps
            tr = np.arange(self.vref.n_frames) * self.vref.frame_time - self.decalage
            try:
                for k, (_, y) in enumerate(channel_curves(self.vref, self.choix.get())):
                    ax.plot(tr, y, lw=0.8, ls="--", color=DISCRET, alpha=0.8,
                            label="source" if k == 0 else None)
            except ValueError:
                pass
        for (nom, y), c in zip(channel_curves(self.vue, self.choix.get()), TEINTES):
            ax.plot(t, y, lw=1, color=c, label=nom)
        ax.set_xlim(0, max(t[-1], self.vue.frame_time))
        ax.set_xlabel("temps (s)", color=DISCRET, fontsize=8)
        ax.set_ylabel("m" if self.choix.get().endswith(POS) else "degrés",
                      color=DISCRET, fontsize=8)
        ax.legend(facecolor=PANNEAU, edgecolor=BORDURE, labelcolor=TEXTE, fontsize=7,
                  loc="upper right")
        self.curseur = ax.axvline(0, color=TEXTE, lw=1)
        if self.frame >= 0:
            self.curseur.set_xdata([self.frame * self.vue.frame_time] * 2)
        self.canvas.draw_idle()

    def _box(self, frame: int) -> None:
        if self.sq is None or frame < 0:
            return
        c, h = self.sq.box(frame, self.suivre.get())
        self.ax3.set_xlim3d(c[0] - h, c[0] + h)
        self.ax3.set_ylim3d(c[1] - h, c[1] + h)
        self.ax3.set_zlim3d(c[2] - h, c[2] + h)
        self.canvas.draw_idle()

    # ------------------------------------------------------------ curseur

    def _frame_ref(self, i: int) -> int:
        """Frame de la source au même instant que la frame i du résultat."""
        t = i * self.vue.frame_time + self.decalage
        return int(min(max(round(t / self.vref.frame_time), 0), self.vref.n_frames - 1))

    def show(self, i: int) -> None:
        """Affiche la frame i (squelette, curseur des courbes, texte)."""
        if self.sq is None or i == self.frame:
            return
        self.frame = i
        p = self.sq.points(i)
        self.os.set_segments(self.sq.segments(i))
        self.pts.set_data_3d(p[:, 0], p[:, 1], p[:, 2])
        if self.os_ref is not None:
            self.os_ref.set_segments(self.sref.segments(self._frame_ref(i)))
        t = i * self.vue.frame_time
        self.curseur.set_xdata([t, t])
        self.info.configure(text=f"frame {i + 1}/{self.vue.n_frames} · {t:.2f} s")
        self._box(i)

    def _on_slide(self, valeur) -> None:
        self.show(int(round(float(valeur))))

    # ------------------------------------------------------------ lecture

    def toggle_play(self) -> None:
        if self.playing:
            self.stop()
        elif self.vue is not None:
            self.playing = True
            self.bouton.configure(text="❚❚ Pause")
            self._tick()

    def stop(self) -> None:
        self.playing = False
        self.bouton.configure(text="▶ Lire")
        if self._job is not None:
            self.after_cancel(self._job)
            self._job = None

    def _tick(self) -> None:
        if not self.playing:
            return
        i = (self.frame + 1) % self.vue.n_frames
        self.echelle.set(i)
        self.show(i)
        self._job = self.after(max(10, int(self.vue.frame_time * 1000)), self._tick)
