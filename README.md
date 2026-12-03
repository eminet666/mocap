# Mocap Tool

Application Python/Tkinter pour préparer des fichiers de motion capture (BVH) et les utiliser dans
**Unity**, **Unreal Engine**, **TouchDesigner** et **Python**. Un fichier à la fois, hors temps réel.

## Installation (Windows, Python 3.12)

```powershell
cd D:\GITHUB\eminet_mocap\mocap
python -m venv .venv312
.\.venv312\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

Blender (5 ou autre version récente) n'est nécessaire que pour l'export **FBX**. Il est cherché dans cet ordre :
chemin saisi dans l'onglet Exporter, variable d'environnement `BLENDER_PATH`, `PATH`, puis
`C:\Program Files\Blender Foundation\Blender *\blender.exe`.

## Les onglets

| Onglet | Rôle |
|---|---|
| **Charger** | Ouvre un `.bvh`, affiche joints, frames, fps, durée, repère, et la hiérarchie. Aperçu : squelette 3D, courbes d'un joint, curseur de frame, lecture. |
| **Traiter** | Traitements optionnels, appliqués dans cet ordre : recadrage (frames) → orientation du départ → suppression d'os (doigts par défaut, mains gardées) → changement de fps → lissage gaussien (en secondes). L'aperçu superpose la source (gris) et le résultat (couleur). |
| **Exporter** | Choix de la cible (repère + échelle), d'un profil de mapping d'os, du format et de ses options, du dossier et du nom. Exporte le résultat des traitements s'il existe, sinon la source. |
| **Journal** | Messages colorés de toute l'application, y compris la sortie de Blender. Le dernier message est rappelé en bas de la fenêtre (clic = ouvre le Journal). |

## Repères par cible

Repère natif des fichiers : **+Z haut, −Y avant, main droite, mètres**.

| Cible | Haut | Avant | Main | Unités par mètre | Statut |
|---|---|---|---|---|---|
| Brut | +Z | −Y | droite | 1 | vérifié (Blender) |
| Unity | +Y | +Z | gauche | 1 | vérifié (FBX Humanoid et CSV) |
| Unreal | +Z | +X | gauche | 100 | non vérifié |
| TouchDesigner | +Y | −Z | droite | 1 | non vérifié (sens « avant ») |
| Personnalisé | au choix | au choix | au choix | au choix | |

Les profils sont dans `conversion.py` (`PROFILS`). **FBX** : choisir un repère main droite (Brut) : Blender gère
lui-même les axes, Unity et Unreal convertissent à l'import.

## Formats d'export

| Format | Contenu | Options |
|---|---|---|
| CSV | `frame`, `time`, une colonne par canal | rotations Euler ou quaternions (x, y, z, w), positions monde, décimales, Excel français (`;` et `,`) |
| JSON | méta, squelette, une entrée par frame | idem sans Excel |
| NPY | tableau `frames × colonnes` + `_meta.json` | idem sans Excel |
| BVH | BVH retraité, relisible par l'application | décimales |
| FBX | via Blender en ligne de commande | chemin de `blender.exe` |

## Mapping d'os

Un profil JSON est un simple renommage (la hiérarchie et le mouvement ne changent pas), dans `profils_mapping\` :

```json
{"nom": "Mon rig", "description": "…", "non_mappes": "garder",
 "os": {"Hips": "pelvis", "Spine": "spine_01"}}
```

`non_mappes` vaut `garder` ou `supprimer` (les parents d'un os mappé sont conservés). Le bouton ↻ de l'onglet
Exporter relit le dossier : on peut éditer les profils sans relancer l'application.

## Utiliser les exports

- **Unity** : exporter en FBX (cible Brut), puis dans l'Inspector du FBX : Rig → **Humanoid** → Apply. Le clip
  fonctionne sur tout personnage Humanoid (Mixamo par exemple). Pour vérifier un CSV : `unity\MocapCsvViewer.cs`
  (CSV cible Unity avec positions monde).
- **TouchDesigner** : `touchdesigner\mocap_csv_sop.py` dessine un CSV avec positions monde (voir l'en-tête du fichier).
- **Python** : NPY + `_meta.json` (noms des colonnes, repère, fps), ou JSON.

## Organisation du code

Logique séparée de l'interface, fichiers de 300 lignes au plus.

```
main.py                 point d'entrée
model.py                MocapData, Joint, Repere
importers/              un module par format d'entrée (bvh_parser, registre load_mocap)
kinematics.py           positions monde des joints
processing.py           recadrage, fps, lissage, suppression d'os
orientation.py          cap de départ
pipeline.py             enchaînement des traitements de l'onglet Traiter
conversion.py           repères (PROFILS) et conversion d'axes / échelle
mapping.py              profils de mapping JSON
export_plan.py          cible + mapping + format → fichiers
exporters/              table, csv_json_npy, bvh_writer, fbx_blender (+ blender_scripts\)
preview_data.py         données de l'aperçu (sans Matplotlib ni Tkinter)
state.py, logbridge.py  session partagée, pont logging → Journal
ui/                     theme, worker, log_panel, preview, tab_load, tab_process, tab_export, app
tests/                  un test par module
```

## Tests

Chaque test se lance avec le fichier d'exemple :

```powershell
python tests\test_pipeline.py data\DANSE_6_force.bvh
python tests\test_export_plan.py data\DANSE_6_force.bvh
python tests\test_logbridge.py
```

Les autres (`test_preview_data`, `test_orientation`, `test_fbx_blender`…) suivent le même modèle.

## Limites connues

- Les joints de doigts de ce système sont inexploitables : supprimés par défaut, mains conservées.
- FBX : Blender donne aux os terminaux (pieds, mains) la longueur de leur parent. Sans effet sur le mouvement,
  Unity Humanoid fonctionne.
- Orientation et échelle dans **Unreal** et sens « avant » dans **TouchDesigner** : à vérifier.
- Entrée : `.bvh` uniquement pour l'instant (`.fbx` et `.blend` prévus : un module par format dans `importers\`).
