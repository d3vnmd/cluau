"""blender_export.py: Roblox preflight + export for Blender (4.2 LTS or newer; tested on 5.3).

Runs INSIDE Blender. It checks the objects you are about to export against Roblox's
mesh specifications, then exports them with the settings from the Creator Docs
(art/blender.md and art/modeling/export-requirements.md), then runs model_check.py
on the exported file when it sits next to this script.

Command line (background, the .blend file is not modified on disk):
    blender -b scene.blend --python blender_export.py -- --out Crate.fbx
    blender -b scene.blend --python blender_export.py -- --out Crate.glb --selected
    blender -b scene.blend --python blender_export.py -- --check-only
Options after "--":
    --out PATH       .fbx (default), .glb or .gltf; default: <blend name>.fbx next to the .blend
    --selected       export only selected objects (default: all visible mesh + armature objects)
    --animation      keep animation (bakes the active action; exactly one action must be in use)
    --kind KIND      budget profile for model_check.py (prop, kit, hero, character, accessory, layered, foliage)
    --check-only     run the preflight and stop

In the Blender UI: open this file in the Text Editor, select your objects and press
Run Script. It exports the selection to <blend name>.fbx and prints the report to the
system console (Window > Toggle System Console on Windows).
"""
from __future__ import annotations

import os
import sys

import bpy  # type: ignore[import-not-found]

TRIANGLE_LIMIT = 20_000
ACCESSORY_LIMIT = 4_000
MAX_INFLUENCES = 4
KINDS = ("prop", "kit", "hero", "character", "accessory", "layered", "foliage")


def parse_args(argv: list[str]) -> dict:
    args = {"out": None, "selected": False, "animation": False, "kind": "prop", "check_only": False}
    if "--" in argv:
        rest = argv[argv.index("--") + 1:]
    else:
        rest = []
        args["selected"] = True  # Text Editor run: use the selection
    def value(i: int, option: str) -> str:
        if i + 1 >= len(rest) or rest[i + 1].startswith("--"):
            raise SystemExit(f"blender_export.py: {option} needs a value")
        return rest[i + 1]

    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--out":
            args["out"] = value(i, a)
            i += 1
        elif a == "--kind":
            args["kind"] = value(i, a)
            if args["kind"] not in KINDS:
                raise SystemExit(f"blender_export.py: --kind must be one of {', '.join(KINDS)}")
            i += 1
        elif a == "--selected":
            args["selected"] = True
        elif a == "--animation":
            args["animation"] = True
        elif a == "--check-only":
            args["check_only"] = True
        else:
            raise SystemExit(f"blender_export.py: unknown option {a}")
        i += 1
    return args


def export_objects(selected_only: bool) -> list:
    view_layer = bpy.context.view_layer
    objs = []
    for o in view_layer.objects:
        if o.type not in ("MESH", "ARMATURE", "EMPTY"):
            continue
        if not o.visible_get():
            continue
        if selected_only and not o.select_get():
            continue
        objs.append(o)
    return objs


def triangles(obj, depsgraph) -> tuple[int, int]:
    """Triangles and n-gons after modifiers (what the exporter writes)."""
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        tris = sum(len(p.vertices) - 2 for p in mesh.polygons)
        ngons = sum(1 for p in mesh.polygons if len(p.vertices) > 4)
    finally:
        evaluated.to_mesh_clear()
    return tris, ngons


def preflight(objs: list, kind: str, animation: bool) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    scene = bpy.context.scene
    units = scene.unit_settings
    if units.system != "NONE":
        warnings.append(f"Scene units are {units.system}: Roblox docs use Unit System = None (1 unit = 1 stud)")
    if abs(units.scale_length - 1.0) > 1e-6:
        warnings.append(f"Scene Unit Scale is {units.scale_length:g}: keep 1.0 with Apply Scalings = FBX Unit Scale")
    depsgraph = bpy.context.evaluated_depsgraph_get()
    meshes = [o for o in objs if o.type == "MESH"]
    if not meshes:
        errors.append("No visible mesh objects to export (select them, or drop --selected)")
    names = {o.name for o in meshes}
    total = 0
    for o in meshes:
        tag = f"[{o.name}]"
        tris, ngons = triangles(o, depsgraph)
        total += tris
        if tris > TRIANGLE_LIMIT:
            errors.append(f"{tag} {tris:,} triangles; Roblox rejects meshes over {TRIANGLE_LIMIT:,} (Decimate or split)")
        if ngons:
            warnings.append(f"{tag} {ngons} n-gons; use quads or triangulate (Face > Triangulate Faces)")
        sx, sy, sz = o.scale
        if min(sx, sy, sz) < 0:
            errors.append(f"{tag} negative scale flips normals on import: apply it (Ctrl+A > Scale) and fix normals")
        elif any(abs(v - 1.0) > 1e-4 for v in (sx, sy, sz)) and not o.parent:
            warnings.append(f"{tag} unapplied scale {tuple(round(v, 3) for v in o.scale)}: Ctrl+A > Scale")
        uv_count = len(o.data.uv_layers)
        if uv_count > 1:
            errors.append(f"{tag} {uv_count} UV maps; Studio uses one: delete the extras in Object Data > UV Maps")
        elif uv_count == 0 and not o.name.endswith(("_InnerCage", "_OuterCage")):
            warnings.append(f"{tag} no UV map: unwrap it (U > Smart UV Project) before texturing")
        used_slots = {p.material_index for p in o.data.polygons}
        slots = [s for i, s in enumerate(o.material_slots) if i in used_slots and s.material]
        if len(slots) > 1:
            warnings.append(f"{tag} {len(slots)} materials; a MeshPart has one: bake to one texture set or split")
        arm = o.find_armature()
        if arm and o.vertex_groups:
            bone_names = {b.name for b in arm.data.bones}
            group_bone = {g.index: g.name for g in o.vertex_groups if g.name in bone_names}
            roots = {b.name for b in arm.data.bones if b.parent is None}
            worst = 0
            root_weighted = False
            for v in o.data.vertices:
                n = 0
                for g in v.groups:
                    if g.group in group_bone and g.weight > 1e-4:
                        n += 1
                        if group_bone[g.group] in roots and len(arm.data.bones) > 1:
                            root_weighted = True
                worst = max(worst, n)
            if worst > MAX_INFLUENCES:
                errors.append(f"{tag} a vertex has {worst} bone weights; limit 4: "
                              "Weight Paint > Weights > Limit Total (4), then Normalize All")
            if root_weighted:
                warnings.append(f"{tag} the root bone has weights; Roblox wants no influences on the root")
    for o in meshes:
        for suffix in ("_InnerCage", "_OuterCage"):
            if o.name.endswith(suffix) and o.name[: -len(suffix)] not in names:
                warnings.append(f"[{o.name}] cage has no mesh named {o.name[: -len(suffix)]}")
        if kind == "layered" and not o.name.endswith(("_InnerCage", "_OuterCage")):
            for suffix in ("_InnerCage", "_OuterCage"):
                if o.name + suffix not in names:
                    errors.append(f"[{o.name}] layered clothing needs {o.name}{suffix}")
    if kind in ("accessory", "layered"):
        render = sum(triangles(o, depsgraph)[0] for o in meshes if not o.name.endswith(("_InnerCage", "_OuterCage")))
        if render > ACCESSORY_LIMIT:
            errors.append(f"accessory has {render:,} triangles; the limit is {ACCESSORY_LIMIT:,}")
    for a in (o for o in objs if o.type == "ARMATURE"):
        if any(abs(v - 1.0) > 1e-4 for v in a.scale):
            warnings.append(f"[{a.name}] armature scale {tuple(round(v, 3) for v in a.scale)}: apply it before skinning")
        if animation:
            actions = set()
            if a.animation_data:
                if a.animation_data.action:
                    actions.add(a.animation_data.action.name)
                for track in a.animation_data.nla_tracks:
                    if not track.mute:
                        actions.update(s.action.name for s in track.strips if s.action)
            if len(actions) > 1:
                errors.append(f"[{a.name}] {len(actions)} actions in use ({', '.join(sorted(actions))}); "
                              "Studio imports one animation per file: mute the NLA tracks you don't export")
    return errors, warnings


def export(path: str, objs: list, animation: bool) -> None:
    for o in bpy.context.view_layer.objects:
        o.select_set(o in objs)
    ext = os.path.splitext(path)[1].lower()
    if ext == ".fbx":
        bpy.ops.export_scene.fbx(
            filepath=path,
            use_selection=True,
            apply_scale_options="FBX_SCALE_UNITS",  # docs: Apply Scalings = FBX Unit Scale
            global_scale=1.0,
            axis_forward="Z",  # docs: Forward = Z Forward
            axis_up="Y",  # docs: Up = Y Up
            path_mode="COPY",  # docs: Path Mode = Copy + Embed Textures
            embed_textures=True,
            add_leaf_bones=False,  # docs: Armature > Add Leaf Bones off
            bake_anim=animation,  # docs: Bake Animation only for keyframed content
            bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=False,
            use_mesh_modifiers=True,
        )
    elif ext in (".glb", ".gltf"):
        bpy.ops.export_scene.gltf(
            filepath=path,
            export_format="GLB" if ext == ".glb" else "GLTF_SEPARATE",
            use_selection=True,
            export_yup=True,
            export_apply=True,
            export_animations=animation,
        )
    else:
        raise SystemExit(f"blender_export.py: unsupported output {ext}: use .fbx, .glb or .gltf")


def run_model_check(path: str, kind: str) -> int | None:
    here = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else ""
    if not here or not os.path.isfile(os.path.join(here, "model_check.py")):
        return None
    sys.path.insert(0, here)
    try:
        import model_check  # type: ignore[import-not-found]
    finally:
        sys.path.pop(0)
    try:
        model = model_check.load(path)
    except model_check.ModelError as err:
        print(f"model_check: {err}")
        return 1
    findings = model_check.check(model, kind)
    print(model_check.report_text(model, findings, kind, None, False))
    return 1 if model_check.verdict(findings) == "FAIL" else 0


def main() -> int:
    args = parse_args(sys.argv)
    objs = export_objects(args["selected"])
    errors, warnings = preflight(objs, args["kind"], args["animation"])
    print(f"Roblox preflight: {len(objs)} objects, {len(errors)} errors, {len(warnings)} warnings")
    for e in errors:
        print(f"  x {e}")
    for w in warnings:
        print(f"  ! {w}")
    if args["check_only"]:
        return 1 if errors else 0
    if errors:
        print("Not exported: fix the errors above first.")
        return 1
    out = args["out"]
    if not out:
        blend = bpy.data.filepath
        if not blend:
            print("Save the .blend first, or pass --out PATH")
            return 1
        out = os.path.splitext(blend)[0] + ".fbx"
    out = os.path.abspath(bpy.path.abspath(out))
    export(out, objs, args["animation"])
    print(f"Exported {out}")
    result = run_model_check(out, args["kind"])
    return result or 0


if __name__ == "__main__":
    code = main()
    if bpy.app.background:
        sys.exit(code)
