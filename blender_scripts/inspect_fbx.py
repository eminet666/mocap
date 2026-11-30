"""Script exécuté DANS Blender : relit un FBX et affiche ses os, ses frames et des positions.

Usage : blender --background --factory-startup --python-exit-code 1 --python inspect_fbx.py -- options.json
options.json : {"fbx": chemin, "frames": [0, 10, ...]}  (indices de frames depuis 0)
Sortie : une ligne "MOCAP_INSPECT {json}".
"""
import json
import sys

import addon_utils
import bpy


def main():
    with open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8") as f:
        opts = json.load(f)
    try:
        addon_utils.enable("io_scene_fbx", default_set=False)
    except Exception as err:  # noqa: BLE001
        print(f"Avertissement : add-on io_scene_fbx non activé ({err})")
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    bpy.ops.import_scene.fbx(filepath=opts["fbx"])
    scene = bpy.context.scene
    arm = next(o for o in scene.objects if o.type == "ARMATURE")
    start, end = (int(v) for v in arm.animation_data.action.frame_range)

    result = {"bones": [b.name for b in arm.data.bones], "frames": end - start + 1,
              "fps": scene.render.fps / scene.render.fps_base, "heads": {}}
    for k in opts["frames"]:
        scene.frame_set(start + int(k))
        result["heads"][str(k)] = {pb.name: list(arm.matrix_world @ pb.head) for pb in arm.pose.bones}
    print("MOCAP_INSPECT " + json.dumps(result))


main()
