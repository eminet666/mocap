# Script SOP (DAT « callbacks ») : dessine un CSV Mocap Tool dans TouchDesigner.
# Prérequis : une Table DAT nommée « csv » dans /project1, chargée avec le CSV exporté
# (cible TouchDesigner, option « Ajouter les positions monde », Excel français décoché).
PARENTS = {
    "RightUpLeg": "Hips", "RightLeg": "RightUpLeg", "RightFoot": "RightLeg",
    "LeftUpLeg": "Hips", "LeftLeg": "LeftUpLeg", "LeftFoot": "LeftLeg",
    "Spine": "Hips", "Spine1": "Spine", "Spine2": "Spine1",
    "Neck": "Spine2", "Neck1": "Neck", "Head": "Neck1",
    "RightShoulder": "Spine2", "RightArm": "RightShoulder",
    "RightForeArm": "RightArm", "RightHand": "RightForeArm",
    "LeftShoulder": "Spine2", "LeftArm": "LeftShoulder",
    "LeftForeArm": "LeftArm", "LeftHand": "LeftForeArm",
}


def onSetupParameters(scriptOp):
    return


def onCook(scriptOp):
    scriptOp.clear()
    t = op("/project1/csv")
    if t is None or t.numRows < 3:
        return
    tete = [c.val for c in t.row(0)]
    dt = float(t[2, 1].val) - float(t[1, 1].val)         # colonne 1 = time (s)
    frame = int(absTime.seconds / dt) % (t.numRows - 1)  # lecture en boucle
    ligne = t.row(frame + 1)
    pts = {}
    for i, nom in enumerate(tete):
        if nom.endswith("_wx"):
            base = nom[:-3]
            p = scriptOp.appendPoint()
            p.x = float(ligne[i].val)
            p.y = float(ligne[tete.index(base + "_wy")].val)
            p.z = float(ligne[tete.index(base + "_wz")].val)
            pts[base] = p
    for enfant, parent in PARENTS.items():
        if enfant in pts and parent in pts:
            poly = scriptOp.appendPoly(2, closed=False, addPoints=False)
            poly[0].point = pts[enfant]
            poly[1].point = pts[parent]
