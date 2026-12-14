"""Regenerates the Blender-exported fixtures in this folder.

Needs Blender's Python module (`pip install bpy`, Python 3.13 for bpy 5.x) or Blender itself:
    python make_blender_fixtures.py            # with pip bpy
    blender -b --python make_blender_fixtures.py
The fixtures are committed, so CI never needs Blender.
"""
import os

import bpy

OUT = os.path.dirname(os.path.abspath(__file__))
FBX_ROBLOX = dict(apply_scale_options="FBX_SCALE_UNITS", axis_forward="Z", axis_up="Y",
                  add_leaf_bones=False, bake_anim=False, path_mode="COPY", embed_textures=True)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "NONE"


def image(name, size):
    img = bpy.data.images.new(name, size, size)
    img.filepath_raw = os.path.join(OUT, name + ".png")
    img.file_format = "PNG"
    img.save()
    return img


def textured(name, size):
    mat = bpy.data.materials.new(name)
    tree = mat.node_tree
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = image(name, size)
    tree.links.new(tex.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
    return mat


def only(*objs):
    for o in bpy.context.view_layer.objects:
        o.select_set(o in objs)


# 1. A clean 2-stud crate, exported with the Roblox settings and with Blender's defaults
reset()
bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 1))
bpy.context.active_object.name = "Crate"
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "crate_roblox.fbx"), **FBX_ROBLOX)
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "crate_blender_default.fbx"))

# 2. A barrel with every common mistake: 2 materials, 2 UV maps, n-gon caps, oversized texture
reset()
bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=1, depth=2, location=(0, 0, 1))
barrel = bpy.context.active_object
barrel.name = "Barrel"
barrel.data.materials.append(textured("BarrelWood", 1024))
barrel.data.materials.append(textured("BarrelBand", 64))
barrel.data.polygons[0].material_index = 1
barrel.data.uv_layers.new(name="Lightmap")
bpy.ops.mesh.primitive_plane_add(size=2, location=(3, 0, 0))
card = bpy.context.active_object
card.name = "LeafCard"
for loop_uv in card.data.uv_layers[0].data:
    loop_uv.uv = (loop_uv.uv[0] * 2, loop_uv.uv[1] * 2)
only(barrel, card)
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "barrel_issues.fbx"), use_selection=True, **FBX_ROBLOX)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "barrel_issues.glb"), export_format="GLB", use_selection=True)
for name in ("BarrelWood", "BarrelBand"):
    os.remove(os.path.join(OUT, name + ".png"))

# 3. A tail rig: 6 weights per vertex, weights on the root bone, leaf bones, two animations
reset()
bpy.ops.object.armature_add()
arm = bpy.context.active_object
arm.name = "TailRig"
bpy.ops.object.mode_set(mode="EDIT")
bones = arm.data.edit_bones
bones[0].name = "Root"
prev = bones[0]
for i in range(5):
    b = bones.new(f"Tail{i}")
    b.head = prev.tail
    b.tail = (0, 0, prev.tail[2] + 1)
    b.parent = prev
    prev = b
bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.3, depth=6, location=(0, 0, 3))
tail = bpy.context.active_object
tail.name = "Tail"
for bone in ["Root"] + [f"Tail{i}" for i in range(5)]:
    tail.vertex_groups.new(name=bone).add([v.index for v in tail.data.vertices], 0.2, "REPLACE")
tail.modifiers.new("Armature", "ARMATURE").object = arm
tail.parent = arm
arm.animation_data_create()
for k, name in enumerate(("Wag", "Curl")):
    action = bpy.data.actions.new(name)
    arm.animation_data.action = action
    pose = arm.pose.bones["Tail2"]
    pose.rotation_mode = "XYZ"
    for frame, angle in ((1, 0.0), (2, 0.5 + k)):
        pose.rotation_euler = (angle, 0, 0)
        pose.keyframe_insert("rotation_euler", frame=frame)
    arm.animation_data.nla_tracks.new().strips.new(name, 1, action)
arm.animation_data.action = None
bpy.context.scene.frame_end = 2
only(arm, tail)
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "tail_rig_issues.fbx"), use_selection=True,
                         apply_scale_options="FBX_SCALE_UNITS", add_leaf_bones=True, bake_anim=True)
print("fixtures written to", OUT)
