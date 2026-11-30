"""Test de l'interface (onglet Charger) : python tests/test_ui.py chemin/vers/fichier.bvh

Ouvre la fenêtre quelques secondes, charge le fichier comme le ferait « Parcourir… »,
puis vérifie l'affichage et le Journal. La fenêtre se ferme toute seule.
"""
import sys
import tempfile
import time
from pathlib import Path

racine = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(racine))
from importers import load_mocap  # noqa: E402
from state import inspection, supported_formats  # noqa: E402
from ui.app import App  # noqa: E402
from ui.theme import COULEURS  # noqa: E402


def attendre(app, condition, delai=30):
    """Fait tourner l'interface jusqu'à ce que condition() soit vraie."""
    fin = time.time() + delai
    while time.time() < fin:
        app.update()
        if condition():
            return True
        time.sleep(0.02)
    return False


def compter(arbre, iid=""):
    """Nombre total d'éléments de l'arbre sous iid."""
    return sum(1 + compter(arbre, e) for e in arbre.get_children(iid))


# 1. Logique d'inspection (sans fenêtre)
data = load_mocap(sys.argv[1])
rows = dict(inspection(data))
assert rows["Joints"] == "59 (21 corps + 38 doigts)" and rows["Frames"] == str(data.n_frames)
assert rows["FPS"] == "24" and rows["Repère"].startswith("+Z haut, -Y avant")
assert supported_formats() == [".bvh"]
print("Inspection :", ", ".join(f"{k} = {v}" for k, v in list(rows.items())[1:5]))

# 2. Fenêtre vide
app = App()
app.update()
assert app.statut.get() == "Aucun fichier chargé" and app.session.source is None
assert [app.notebook.tab(t, "text") for t in app.notebook.tabs()] == ["Charger", "Traiter", "Exporter", "Journal"]
assert compter(app.charger.arbre) == 0
print("Fenêtre vide : 4 onglets, aucun fichier")

# 3. Chargement dans un thread
app.charger.load(sys.argv[1])
assert app.charger.busy and "disabled" in app.charger.bouton.state()      # bouton bloqué pendant le chargement
assert attendre(app, lambda: app.session.source is not None)
assert attendre(app, lambda: "Chargé :" in app.journal.content())
assert not app.charger.busy and "disabled" not in app.charger.bouton.state()
assert app.charger.valeurs["Frames"].cget("text") == str(data.n_frames)
assert app.charger.valeurs["Joints"].cget("text") == "59 (21 corps + 38 doigts)"
arbre = app.charger.arbre
assert compter(arbre) == 59 and arbre.item(arbre.get_children()[0], "text") == "Hips"
doigts = [i for i in range(59) if "doigt" in arbre.item(str(i), "tags")]
assert len(doigts) == 38
assert Path(sys.argv[1]).name in app.statut.get() and "59 joints" in app.statut.get()
journal = app.journal.content()
assert "Chargement de" in journal and "INFO" in journal and "OK" in journal
print(f"Chargement : {compter(arbre)} joints affichés, {len(doigts)} doigts grisés, statut « {app.statut.get()} »")

# 4. Erreurs : fichier absent, fichier invalide
source = app.session.source
with tempfile.TemporaryDirectory() as tmp:
    faux = Path(tmp) / "casse.bvh"
    faux.write_text("ceci n'est pas un BVH", encoding="utf-8")
    for chemin in (Path(tmp) / "absent.bvh", faux):
        nb = app.journal.content().count("ERREUR")
        app.charger.load(chemin)
        assert attendre(app, lambda: app.journal.content().count("ERREUR") > nb)
        assert not app.charger.busy
assert app.session.source is source                      # les données chargées sont conservées
assert compter(arbre) == 59
print("Erreurs : fichier absent et fichier invalide signalés dans le Journal, données conservées")

# 5. Couleurs du Journal
for niveau in ("info", "ok", "avert", "erreur"):
    assert app.journal.text.tag_cget(niveau, "foreground") == COULEURS[
        {"info": "bleu", "ok": "ok", "avert": "avert", "erreur": "erreur"}[niveau]]
print("Journal : couleurs par niveau OK")

app.destroy()
print("OK")
