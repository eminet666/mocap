"""Script exécuté DANS Blender (pas dans le venv du projet) : BVH -> FBX.

Usage : blender --background --factory-startup --python-exit-code 1 --python bvh_to_fbx.py -- options.json
Il est lancé par exporters/fbx_blender.py, qui prépare le fichier d'options.
"""
import json
import sys

import addon_utils
import bpy


def activer(module):
    """Active un add-on d'import/export s'il ne l'est pas déjà."""
    try:
        addon_utils.enable(module, default_set=False)
    except Exception as err:  # noqa: BLE001
        print(f"Avertissement : add-on {module} non activé ({err})")


def main():
    with open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8") as f:
        opts = json.load(f)
    activer("io_anim_bvh")
    activer("io_scene_fbx")

    for obj in list(bpy.data.objects):                     # scène vide
        bpy.data.objects.remove(obj, do_unlink=True)

    bpy.ops.import_anim.bvh(
        filepath=opts["bvh"], axis_forward=opts["import_forward"], axis_up=opts["import_up"],
        global_scale=opts["import_scale"], frame_start=1, use_fps_scale=False,
        update_scene_fps=True, update_scene_duration=True, rotate_mode="NATIVE")

    scene = bpy.context.scene
    armatures = [o for o in scene.objects if o.type == "ARMATURE"]
    if len(armatures) != 1:
        raise RuntimeError(f"{len(armatures)} armature(s) importée(s), 1 attendue")
    arm = armatures[0]
    if opts.get("armature_name"):
        arm.name = opts["armature_name"]

    fps = float(opts["fps"])                                # fps exact du mouvement
    scene.render.fps = round(fps)
    scene.render.fps_base = round(fps) / fps
    action = arm.animation_data.action
    scene.frame_start, scene.frame_end = int(action.frame_range[0]), int(action.frame_range[1])

    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm

    e = opts["export"]
    bpy.ops.export_scene.fbx(
        filepath=opts["fbx"], use_selection=True, object_types={"ARMATURE"},
        axis_forward=e["axis_forward"], axis_up=e["axis_up"], global_scale=e["global_scale"],
        apply_unit_scale=True, apply_scale_options=e["apply_scale_options"],
        add_leaf_bones=e["add_leaf_bones"], primary_bone_axis=e["primary_bone_axis"],
        secondary_bone_axis=e["secondary_bone_axis"],
        bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True,
        bake_anim_step=1.0, bake_anim_simplify_factor=0.0)

    print("MOCAP_FBX_OK", len(arm.data.bones), scene.frame_end - scene.frame_start + 1)


main()
