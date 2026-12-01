"""Thème sombre (accents violet et bleu) pour Tkinter/ttk."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

COULEURS = {
    "fond": "#12121c", "panneau": "#1b1b2b", "panneau2": "#26263c", "bordure": "#34344d",
    "texte": "#e8e8f4", "discret": "#8b8ba8",
    "violet": "#8b6cff", "bleu": "#4da3ff",
    "ok": "#5fd39a", "avert": "#f2b84b", "erreur": "#ff6b81",
}


def apply_theme(root: tk.Misc) -> None:
    """Applique le thème sombre à toute l'application."""
    c = COULEURS
    root.configure(bg=c["fond"])
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", background=c["fond"], foreground=c["texte"], fieldbackground=c["panneau"],
                bordercolor=c["bordure"], lightcolor=c["bordure"], darkcolor=c["bordure"],
                troughcolor=c["panneau"], focuscolor=c["violet"], font=("Segoe UI", 10))
    s.configure("TFrame", background=c["fond"])
    s.configure("Panneau.TFrame", background=c["panneau"])
    s.configure("TLabel", background=c["fond"], foreground=c["texte"])
    s.configure("Panneau.TLabel", background=c["panneau"])
    s.configure("Discret.TLabel", foreground=c["discret"])
    s.configure("PanneauDiscret.TLabel", background=c["panneau"], foreground=c["discret"])
    s.configure("Titre.TLabel", font=("Segoe UI Semibold", 13), foreground=c["violet"])
    s.configure("Valeur.TLabel", background=c["panneau"], foreground=c["bleu"])
    s.configure("TButton", background=c["panneau2"], foreground=c["texte"], padding=(14, 7), borderwidth=0)
    s.map("TButton", background=[("active", c["violet"]), ("disabled", c["panneau"])],
          foreground=[("disabled", c["discret"])])
    s.configure("Accent.TButton", background=c["violet"], foreground="#ffffff")
    s.map("Accent.TButton", background=[("active", c["bleu"]), ("disabled", c["panneau"])])
    s.configure("TEntry", fieldbackground=c["panneau"], foreground=c["texte"], insertcolor=c["texte"])
    s.configure("TNotebook", background=c["fond"], borderwidth=0)
    s.configure("TNotebook.Tab", background=c["panneau"], foreground=c["discret"],
                padding=(20, 9), borderwidth=0)
    s.map("TNotebook.Tab", background=[("selected", c["panneau2"])],
          foreground=[("selected", c["violet"])])
    s.configure("Treeview", background=c["panneau"], fieldbackground=c["panneau"],
                foreground=c["texte"], rowheight=22, borderwidth=0)
    s.map("Treeview", background=[("selected", c["violet"])], foreground=[("selected", "#ffffff")])
    s.configure("Treeview.Heading", background=c["panneau2"], foreground=c["texte"], relief="flat")
    s.configure("Vertical.TScrollbar", background=c["panneau2"], troughcolor=c["panneau"],
                bordercolor=c["panneau"], lightcolor=c["panneau2"], darkcolor=c["panneau2"],
                arrowcolor=c["texte"], relief="flat")
    s.map("Vertical.TScrollbar", background=[("active", c["violet"])])

    # Cases à cocher
    s.configure("TCheckbutton", background=c["fond"], foreground=c["texte"], focuscolor=c["fond"])
    s.map("TCheckbutton", background=[("active", c["fond"])], foreground=[("active", c["violet"])],
          indicatorcolor=[("selected", c["violet"]), ("!selected", c["panneau"])])
    # Liste déroulante
    s.configure("TCombobox", fieldbackground=c["panneau"], background=c["panneau2"],
                foreground=c["texte"], arrowcolor=c["texte"], bordercolor=c["bordure"],
                selectbackground=c["panneau"], selectforeground=c["texte"])
    s.map("TCombobox", fieldbackground=[("readonly", c["panneau"])],
          foreground=[("readonly", c["texte"])],
          selectbackground=[("readonly", c["panneau"])], selectforeground=[("readonly", c["texte"])])
    root.option_add("*TCombobox*Listbox.background", c["panneau"])
    root.option_add("*TCombobox*Listbox.foreground", c["texte"])
    root.option_add("*TCombobox*Listbox.selectBackground", c["violet"])
    root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
    # Curseur de frame
    s.configure("Horizontal.TScale", background=c["violet"], troughcolor=c["panneau2"],
                bordercolor=c["fond"], lightcolor=c["violet"], darkcolor=c["violet"])
    s.map("Horizontal.TScale", background=[("active", c["bleu"])])
    # Cases et champs numériques sur fond « panneau »
    s.configure("Panneau.TCheckbutton", background=c["panneau"], foreground=c["texte"],
                focuscolor=c["panneau"])
    s.map("Panneau.TCheckbutton", background=[("active", c["panneau"])],
          foreground=[("active", c["violet"])],
          indicatorcolor=[("selected", c["violet"]), ("!selected", c["panneau2"])])
    s.configure("TSpinbox", fieldbackground=c["panneau2"], background=c["panneau2"],
                foreground=c["texte"], insertcolor=c["texte"], arrowcolor=c["texte"],
                bordercolor=c["bordure"])
    s.map("TSpinbox", background=[("active", c["violet"])])
