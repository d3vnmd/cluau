#!/usr/bin/env python3
"""Tests for skills/cluau/scripts/model_check.py.

Two kinds of input:
- real Blender 5.3 exports in tests/fixtures/models (regenerate with make_blender_fixtures.py), and
- files written here byte by byte (binary FBX 7.4 and 7.5 with zlib arrays, ASCII FBX, OBJ, glTF, GLB),
  so every parser path runs without any 3D software installed.
"""
from __future__ import annotations

import base64
import contextlib
import importlib.util
import io
import json
import os
import re
import struct
import sys
import tempfile
import unittest
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "skills", "cluau", "scripts")
MODELS = os.path.join(ROOT, "tests", "fixtures", "models")
REFERENCE = os.path.join(ROOT, "skills", "cluau", "references", "model-specs.md")

spec = importlib.util.spec_from_file_location("model_check", os.path.join(SCRIPTS, "model_check.py"))
assert spec and spec.loader
mc = importlib.util.module_from_spec(spec)
sys.modules["model_check"] = mc
spec.loader.exec_module(mc)


def codes(findings):
    return {f.code for f in findings}


def png_header(w: int, h: int) -> bytes:
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    chunk = struct.pack(">I", len(ihdr)) + b"IHDR" + ihdr + struct.pack(">I", zlib.crc32(b"IHDR" + ihdr))
    return b"\x89PNG\r\n\x1a\n" + chunk


def jpg_header(w: int, h: int) -> bytes:
    app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    sof = b"\xff\xc0" + struct.pack(">HBHHB", 11, 8, h, w, 1) + b"\x01\x11\x00"
    return b"\xff\xd8" + app0 + sof + b"\xff\xd9"


# --------------------------------------------------------------------------------------
# A tiny binary FBX writer (enough of the format for the parser: nodes, typed props, arrays)
# --------------------------------------------------------------------------------------
def fbx_prop(value) -> bytes:
    if isinstance(value, bool):
        return b"C" + bytes([value])
    if isinstance(value, int):
        return b"L" + struct.pack("<q", value) if abs(value) > 2**31 - 1 else b"I" + struct.pack("<i", value)
    if isinstance(value, float):
        return b"D" + struct.pack("<d", value)
    if isinstance(value, bytes):
        return b"R" + struct.pack("<I", len(value)) + value
    if isinstance(value, str):
        raw = value.encode("utf-8")
        return b"S" + struct.pack("<I", len(raw)) + raw
    if isinstance(value, tuple):  # ("d"|"i", [values], compress)
        code, values, compress = value
        data = struct.pack("<" + code * len(values), *values)
        payload = zlib.compress(data) if compress else data
        return code.encode() + struct.pack("<III", len(values), 1 if compress else 0, len(payload)) + payload
    raise TypeError(value)


def fbx_node(name, props=(), children=(), offset=0, wide=False):
    head = struct.Struct("<QQQ" if wide else "<III")
    prop_bytes = b"".join(fbx_prop(p) for p in props)
    name_b = name.encode()
    start = offset + head.size + 1 + len(name_b) + len(prop_bytes)
    body = b""
    for child in children:
        body += fbx_node(*child, offset=start + len(body), wide=wide)
    if children:
        body += b"\x00" * (head.size + 1)
    end = start + len(body)
    return head.pack(end, len(props), len(prop_bytes)) + bytes([len(name_b)]) + name_b + prop_bytes + body


def p70(*entries):
    return ("Properties70", (), [("P", e) for e in entries])


def fbx_binary(version: int, top_nodes, compress=True) -> bytes:
    wide = version >= 7500
    out = b"Kaydara FBX Binary  \x00\x1a\x00" + struct.pack("<I", version)
    for node in top_nodes:
        out += fbx_node(*node, offset=len(out), wide=wide)
    out += b"\x00" * (25 if wide else 13)
    return out


def cube_scene(compress=True, scale=1.0, tris_only=False, extra_objects=(), extra_conns=()):
    verts = [-1.0, -1, -1, 1, -1, -1, 1, 1, -1, -1, 1, -1, -1, -1, 1, 1, -1, 1, 1, 1, 1, -1, 1, 1]
    quads = [[0, 1, 2, 3], [4, 7, 6, 5], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]]
    if tris_only:
        polys = [t for q in quads for t in ([q[0], q[1], q[2]], [q[0], q[2], q[3]])]
    else:
        polys = quads
    pvi = []
    for poly in polys:
        pvi.extend(poly[:-1] + [~poly[-1]])
    uv = [0.0, 0.0, 1.0, 0.0, 1.0, 1.0, 0.0, 1.0]
    uv_index = [k % 4 for k in range(len(pvi))]
    geometry = ("Geometry", (10, "Box\x00\x01Geometry", "Mesh"), [
        ("Vertices", [("d", verts, compress)]),
        ("PolygonVertexIndex", [("i", pvi, compress)]),
        ("LayerElementUV", [0], [
            ("MappingInformationType", ["ByPolygonVertex"]),
            ("ReferenceInformationType", ["IndexToDirect"]),
            ("UV", [("d", uv, compress)]),
            ("UVIndex", [("i", uv_index, compress)]),
        ]),
    ])
    model = ("Model", (20, "Box\x00\x01Model", "Mesh"), [
        p70(["Lcl Scaling", "Lcl Scaling", "", "A", scale, scale, scale]),
    ])
    objects = ("Objects", (), [geometry, model, *extra_objects])
    conns = ("Connections", (), [("C", ["OO", 20, 0]), ("C", ["OO", 10, 20]), *extra_conns])
    settings = ("GlobalSettings", (), [p70(["UpAxis", "int", "Integer", "", 1],
                                           ["UnitScaleFactor", "double", "Number", "", 100.0])])
    header = ("FBXHeaderExtension", (), [("FBXVersion", [7400])])
    return [header, ("Creator", ["cluau test writer"]), settings, objects, conns]


ASCII_FBX = """; FBX 7.4.0 project file
FBXHeaderExtension:  {
\tFBXVersion: 7400
}
GlobalSettings:  {
\tProperties70:  {
\t\tP: "UpAxis", "int", "Integer", "",1
\t\tP: "UnitScaleFactor", "double", "Number", "",100
\t}
}
Objects:  {
\tGeometry: 100, "Geometry::Wedge", "Mesh" {
\t\tVertices: *18 {
\t\t\ta: 0,0,0,2,0,0,0,2,0,0,0,2,2,0,2,0,2,2
\t\t}
\t\tPolygonVertexIndex: *18 {
\t\t\ta: 0,1,-3,3,5,-5,0,3,4,-2,0,2,5,-4,1,4,5,-3
\t\t}
\t}
\tModel: 200, "Model::Wedge", "Mesh" {
\t\tProperties70:  {
\t\t\tP: "Lcl Translation", "Lcl Translation", "", "A",0,5,0
\t\t}
\t}
\tMaterial: 300, "Material::Stone", "" {
\t}
\tTexture: 400, "Texture::Stone", "" {
\t\tRelativeFilename: "stone.png"
\t}
}
Connections:  {
\tC: "OO",200,0
\tC: "OO",100,200
\tC: "OO",300,200
\tC: "OP",400,300, "DiffuseColor"
}
"""


def gltf_document(positions, indices, *, uv=None, uv_sets=1, materials=(None,), joints=None, weights=None,
                  animations=0, image=None, mode=4):
    blob = b""
    views, accessors = [], []

    def add(data: bytes, ctype: int, count: int, atype: str, minmax=None):
        nonlocal blob
        while len(blob) % 4:
            blob += b"\x00"
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)})
        blob += data
        acc = {"bufferView": len(views) - 1, "componentType": ctype, "count": count, "type": atype}
        if minmax:
            acc["min"], acc["max"] = minmax
        accessors.append(acc)
        return len(accessors) - 1

    flat = [c for p in positions for c in p]
    pos_i = add(struct.pack(f"<{len(flat)}f", *flat), 5126, len(positions), "VEC3",
                ([min(p[i] for p in positions) for i in range(3)], [max(p[i] for p in positions) for i in range(3)]))
    idx_i = add(struct.pack(f"<{len(indices)}H", *indices), 5123, len(indices), "SCALAR")
    attrs = {"POSITION": pos_i}
    if uv is not None:
        flat_uv = [c for t in uv for c in t]
        for s in range(uv_sets):
            attrs[f"TEXCOORD_{s}"] = add(struct.pack(f"<{len(flat_uv)}f", *flat_uv), 5126, len(uv), "VEC2")
    if joints is not None:
        for s, (js, ws) in enumerate(zip(joints, weights)):
            jflat = [c for j in js for c in j]
            wflat = [c for w in ws for c in w]
            attrs[f"JOINTS_{s}"] = add(struct.pack(f"<{len(jflat)}B", *jflat), 5121, len(js), "VEC4")
            attrs[f"WEIGHTS_{s}"] = add(struct.pack(f"<{len(wflat)}f", *wflat), 5126, len(ws), "VEC4")
    prims = []
    for m in materials:
        prim = {"attributes": attrs, "indices": idx_i, "mode": mode}
        if m is not None:
            prim["material"] = m
        prims.append(prim)
    doc = {"asset": {"version": "2.0", "generator": "cluau test"}, "scene": 0, "scenes": [{"nodes": [0]}],
           "nodes": [{"name": "Thing", "mesh": 0}], "meshes": [{"name": "Thing", "primitives": prims}],
           "accessors": accessors, "bufferViews": views}
    used_materials = [m for m in materials if m is not None]
    if used_materials:
        doc["materials"] = [{"name": f"m{i}"} for i in range(max(used_materials) + 1)]
    if image is not None:
        while len(blob) % 4:
            blob += b"\x00"
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(image)})
        blob += image
        doc["images"] = [{"name": "albedo", "bufferView": len(views) - 1, "mimeType": "image/png"}]
        doc["textures"] = [{"source": 0}]
        doc.setdefault("materials", [{"name": "m0"}])[0]["pbrMetallicRoughness"] = {"baseColorTexture": {"index": 0}}
    if joints is not None:
        doc["nodes"][0]["skin"] = 0
        doc["nodes"].extend([{"name": "Root", "children": [2]}, {"name": "Spine", "children": [3]},
                             {"name": "Chest", "children": [4]}, {"name": "Neck", "children": [5]},
                             {"name": "Head"}])
        doc["skins"] = [{"joints": [1, 2, 3, 4, 5]}]
    if animations:
        doc["animations"] = [{"name": f"a{i}", "channels": [], "samplers": []} for i in range(animations)]
    return doc, blob


def write_glb(path, doc, blob):
    doc = dict(doc)
    doc["buffers"] = [{"byteLength": len(blob)}]
    js = json.dumps(doc).encode()
    js += b" " * ((4 - len(js) % 4) % 4)
    blob += b"\x00" * ((4 - len(blob) % 4) % 4)
    total = 12 + 8 + len(js) + 8 + len(blob)
    with open(path, "wb") as f:
        f.write(b"glTF" + struct.pack("<II", 2, total))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + blob)


def write_gltf(path, doc, blob):
    doc = dict(doc)
    doc["buffers"] = [{"byteLength": len(blob),
                       "uri": "data:application/octet-stream;base64," + base64.b64encode(blob).decode()}]
    with open(path, "w") as f:
        json.dump(doc, f)


CUBE_POS = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
CUBE_TRIS = [0, 2, 1, 0, 3, 2, 4, 5, 6, 4, 6, 7, 0, 1, 5, 0, 5, 4, 1, 2, 6, 1, 6, 5, 2, 3, 7, 2, 7, 6, 3, 0, 4, 3, 4, 7]


def grid_obj(n: int) -> str:
    """An n x n quad grid, closed into a box-ish slab by a second grid underneath (2*2*n*n triangles)."""
    lines = []
    for layer in (0.0, 0.1):
        for y in range(n + 1):
            for x in range(n + 1):
                lines.append(f"v {x * 0.1:.3f} {layer} {y * 0.1:.3f}")
    row = n + 1
    off = row * row
    for layer_off in (0, off):
        for y in range(n):
            for x in range(n):
                a = layer_off + y * row + x + 1
                lines.append(f"f {a} {a + 1} {a + row + 1} {a + row}")
    return "\n".join(lines) + "\n"


class TempDirTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def path(self, name: str) -> str:
        return os.path.join(self.dir, name)

    def write(self, name: str, data) -> str:
        p = self.path(name)
        with open(p, "wb" if isinstance(data, bytes) else "w") as f:
            f.write(data)
        return p


class BlenderFixtureTests(unittest.TestCase):
    """Real exports from Blender 5.3 with the settings in references/model-specs.md."""

    def load(self, name):
        model = mc.load(os.path.join(MODELS, name))
        return model, mc.check(model)

    def test_roblox_settings_import_at_true_size(self):
        model, findings = self.load("crate_roblox.fbx")
        self.assertEqual(model.fmt, "FBX 7.4 binary")
        self.assertEqual([round(v, 3) for v in model.size], [2.0, 2.0, 2.0])
        self.assertEqual(sum(m.triangles for m in model.meshes), 12)
        self.assertEqual(findings, [])

    def test_blender_default_fbx_is_100x_too_big(self):
        model, findings = self.load("crate_blender_default.fbx")
        self.assertEqual([round(v) for v in model.size], [200, 200, 200])
        self.assertIn("MC018", codes(findings))

    def test_barrel_mistakes_in_fbx_and_glb(self):
        for name in ("barrel_issues.fbx", "barrel_issues.glb"):
            with self.subTest(name):
                model, findings = self.load(name)
                barrel = next(m for m in model.meshes if m.name == "Barrel")
                self.assertEqual(barrel.uv_sets, 2)
                self.assertEqual(barrel.materials, 2)
                self.assertEqual(barrel.triangles, 44)
                found = codes(findings)
                self.assertTrue({"MC005", "MC010", "MC012", "MC013", "MC014", "MC031"} <= found, found)
                sizes = sorted((t.width, t.fmt, t.embedded) for t in model.textures)
                self.assertEqual(sizes, [(64, "png", True), (1024, "png", True)])
        fbx_model, fbx_findings = self.load("barrel_issues.fbx")
        self.assertIn("MC011", codes(fbx_findings))  # FBX keeps n-gons; glTF is triangulated

    def test_rig_mistakes(self):
        model, findings = self.load("tail_rig_issues.fbx")
        found = codes(findings)
        self.assertTrue({"MC004", "MC006", "MC015", "MC016"} <= found, found)
        self.assertIn("Tail4_end", model.bones)
        self.assertEqual(model.meshes[0].max_influences, 6)


class BinaryFbxTests(TempDirTest):
    def test_versions_and_compression(self):
        for version in (7400, 7500, 7700):
            for compress in (True, False):
                with self.subTest(version=version, compress=compress):
                    p = self.write(f"box{version}{compress}.fbx", fbx_binary(version, cube_scene(compress)))
                    model = mc.load(p)
                    self.assertEqual(model.fmt, f"FBX {version / 1000:.1f} binary")
                    mesh = model.meshes[0]
                    self.assertEqual((mesh.triangles, mesh.vertices, mesh.uv_sets, mesh.ngons), (12, 8, 1, 0))
                    self.assertEqual(mesh.open_edges, 0)
                    self.assertEqual(model.size, (2.0, 2.0, 2.0))
                    self.assertEqual(model.generator, "cluau test writer")

    def test_node_scale_is_applied(self):
        model = mc.load(self.write("big.fbx", fbx_binary(7400, cube_scene(scale=100.0))))
        self.assertEqual([round(v) for v in model.size], [200, 200, 200])
        self.assertIn("MC018", codes(mc.check(model)))

    def test_oversized_model_is_an_error(self):
        model = mc.load(self.write("huge.fbx", fbx_binary(7400, cube_scene(scale=1500.0))))
        f = [x for x in mc.check(model) if x.code == "MC018"]
        self.assertEqual(f[0].severity, "error")

    def test_embedded_texture_is_measured(self):
        extra = [("Material", (30, "Wood\x00\x01Material", ""), []),
                 ("Texture", (40, "Wood\x00\x01Texture", ""), []),
                 ("Video", (50, "Wood\x00\x01Video", "Clip"),
                  [("RelativeFilename", ["Wood.png"]), ("Content", [png_header(4096, 2048)])])]
        conns = [("C", ["OO", 30, 20]), ("C", ["OP", 40, 30, "DiffuseColor"]), ("C", ["OO", 50, 40])]
        model = mc.load(self.write("tex.fbx", fbx_binary(7400, cube_scene(extra_objects=extra, extra_conns=conns))))
        t = model.textures[0]
        self.assertEqual((t.name, t.width, t.height, t.embedded, t.channel), ("Wood.png", 4096, 2048, True, "color"))
        self.assertTrue(model.meshes[0].has_textures)
        self.assertIn("MC031", codes(mc.check(model)))

    def test_damaged_header(self):
        data = bytearray(fbx_binary(7400, cube_scene()))
        data[20:23] = b"   "
        with self.assertRaises(mc.ModelError):
            mc.load(self.write("bad.fbx", bytes(data)))


class AsciiFbxTests(TempDirTest):
    def test_ascii_mesh_texture_and_transform(self):
        model = mc.load(self.write("wedge.fbx", ASCII_FBX))
        self.assertEqual(model.fmt, "FBX 7.4 ASCII")
        mesh = model.meshes[0]
        self.assertEqual((mesh.name, mesh.triangles, mesh.vertices, mesh.faces), ("Wedge", 8, 6, 5))
        self.assertEqual(mesh.open_edges, 0)
        self.assertEqual(model.size, (2.0, 2.0, 2.0))
        self.assertEqual(model.textures[0].name, "stone.png")
        self.assertTrue(model.textures[0].missing)
        found = codes(mc.check(model))
        self.assertIn("MC019", found)
        self.assertIn("MC021", found)  # textured but no UVs

    def test_ascii_texture_next_to_file_is_read(self):
        self.write("stone.png", png_header(512, 512))
        model = mc.load(self.write("wedge.fbx", ASCII_FBX))
        t = model.textures[0]
        self.assertEqual((t.width, t.missing, t.embedded), (512, False, False))


class ObjTests(TempDirTest):
    def test_ngons_materials_negative_indices_and_mtl(self):
        self.write("crate.mtl", "newmtl A\nmap_Kd crate.png\nnewmtl B\nnorm crate_n.png\n")
        self.write("crate.png", png_header(256, 256))
        obj = ("# Blender 5.3\nmtllib crate.mtl\no Crate\n"
               "v 0 0 0\nv 1 0 0\nv 1.5 1 0\nv 0.5 1.5 0\nv -0.5 1 0\n"
               "vt 0 0\nvt 1 0\nvt 2 1\n"
               "usemtl A\nf -5/1 -4/2 -3/3 -2/1 -1/2\nusemtl B\nf 1/1 2/2 3/3\n")
        model = mc.load(self.write("crate.obj", obj))
        m = model.meshes[0]
        self.assertEqual((m.name, m.triangles, m.ngons, m.materials, m.uv_sets), ("Crate", 4, 1, 2, 1))
        self.assertEqual(m.uv_max, (2.0, 1.0))
        found = codes(mc.check(model))
        self.assertTrue({"MC010", "MC011", "MC013", "MC014", "MC019"} <= found, found)
        texture_state = sorted((t.name, t.missing) for t in model.textures)
        self.assertEqual(texture_state, [("crate.png", False), ("crate_n.png", True)])

    def test_triangle_limit(self):
        model = mc.load(self.write("slab.obj", grid_obj(71)))  # 2 * 2 * 71 * 71 = 20,164 triangles
        self.assertEqual(model.meshes[0].triangles, 20_164)
        error = [f for f in mc.check(model) if f.code == "MC001"]
        self.assertEqual(error[0].severity, "error")

    def test_budget_scales_with_genre(self):
        model = mc.load(self.write("slab.obj", grid_obj(23)))  # 2,116 triangles
        self.assertIn("MC030", codes(mc.check(model, "prop", None)))
        self.assertIn("MC030", codes(mc.check(model, "prop", "obby")))  # 1,500 budget
        self.assertNotIn("MC030", codes(mc.check(model, "prop", "horror")))  # 2,500 budget
        self.assertNotIn("MC030", codes(mc.check(model, "hero", None)))

    def test_utf16_and_bad_numbers(self):
        p = self.path("u16.obj")
        with open(p, "wb") as f:
            f.write("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n".encode("utf-16"))
        self.assertEqual(mc.load(p).meshes[0].triangles, 1)
        with self.assertRaises(mc.ModelError):
            mc.load(self.write("bad.obj", "v 1 2 3.1+e2\n"))


class GltfTests(TempDirTest):
    def test_glb_and_gltf_agree(self):
        doc, blob = gltf_document(CUBE_POS, CUBE_TRIS)
        write_glb(self.path("cube.glb"), doc, blob)
        write_gltf(self.path("cube.gltf"), doc, blob)
        for name, fmt in (("cube.glb", "GLB"), ("cube.gltf", "glTF")):
            model = mc.load(self.path(name))
            self.assertEqual(model.fmt, fmt)
            self.assertEqual((model.meshes[0].triangles, model.meshes[0].open_edges), (12, 0))
            self.assertEqual(model.size, (2.0, 2.0, 2.0))
            self.assertEqual(mc.check(model), [])

    def test_strip_and_fan_triangle_counts(self):
        quad = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0)]
        for mode, idx, tris in ((5, [0, 1, 2, 3], 2), (6, [0, 1, 3, 2], 2), (1, [0, 1, 2, 3], 0)):
            doc, blob = gltf_document(quad, idx, mode=mode)
            write_glb(self.path(f"m{mode}.glb"), doc, blob)
            self.assertEqual(mc.load(self.path(f"m{mode}.glb")).meshes[0].triangles, tris)

    def test_uv_sets_materials_texture_animation(self):
        uv = [(0, 0)] * 8
        doc, blob = gltf_document(CUBE_POS, CUBE_TRIS, uv=uv, uv_sets=2, materials=(0, 1),
                                  image=png_header(8192, 8192), animations=2)
        write_glb(self.path("busy.glb"), doc, blob)
        model = mc.load(self.path("busy.glb"))
        m = model.meshes[0]
        self.assertEqual((m.uv_sets, m.materials, m.triangles), (2, 2, 24))
        self.assertEqual((model.textures[0].width, model.textures[0].embedded), (8192, True))
        found = codes(mc.check(model))
        self.assertTrue({"MC005", "MC006", "MC007", "MC010"} <= found, found)

    def test_skin_influences_and_root_weights(self):
        js = [[(0, 1, 2, 3)] * 8, [(4, 0, 0, 0)] * 8]
        ws = [[(0.2, 0.2, 0.2, 0.2)] * 8, [(0.2, 0, 0, 0)] * 8]
        doc, blob = gltf_document(CUBE_POS, CUBE_TRIS, joints=js, weights=ws)
        write_glb(self.path("skin.glb"), doc, blob)
        model = mc.load(self.path("skin.glb"))
        self.assertEqual(model.bones, ["Root", "Spine", "Chest", "Neck", "Head"])
        self.assertEqual(model.meshes[0].max_influences, 5)
        found = codes(mc.check(model, "character"))
        self.assertTrue({"MC004", "MC015"} <= found, found)

    def test_missing_external_buffer(self):
        doc, blob = gltf_document(CUBE_POS, CUBE_TRIS)
        doc["buffers"] = [{"byteLength": len(blob), "uri": "missing.bin"}]
        with open(self.path("ext.gltf"), "w") as f:
            json.dump(doc, f)
        with self.assertRaises(mc.ModelError):
            mc.load(self.path("ext.gltf"))


class DamagedFileTests(TempDirTest):
    """Found by fuzzing: a damaged file must give a ModelError verdict — never a hang, a MemoryError or a traceback."""

    def assert_rejected(self, name, data, fragment):
        with self.assertRaises(mc.ModelError) as ctx:
            mc.load(self.write(name, data))
        self.assertIn(fragment, str(ctx.exception))

    def test_truncated_ascii_fbx_string_does_not_hang(self):
        cut = ASCII_FBX.index('"', ASCII_FBX.index("Model:")) + 3
        self.assert_rejected("cut.fbx", ASCII_FBX[:cut], "truncated")

    def test_huge_fbx_array_count(self):
        data = bytearray(fbx_binary(7400, cube_scene(compress=False)))
        at = data.index(b"Vertices") + len(b"Vertices")
        self.assertEqual(data[at:at + 1], b"d")
        data[at + 1:at + 5] = struct.pack("<I", 0xFFFFFFF0)
        self.assert_rejected("huge.fbx", bytes(data), "damaged file")

    def test_fbx_array_length_mismatch(self):
        data = bytearray(fbx_binary(7400, cube_scene(compress=False)))
        at = data.index(b"Vertices") + len(b"Vertices")
        count = struct.unpack_from("<I", data, at + 1)[0]
        data[at + 1:at + 5] = struct.pack("<I", count + 3)
        self.assert_rejected("short.fbx", bytes(data), "header says")

    def test_fbx_node_end_pointing_backwards(self):
        data = bytearray(fbx_binary(7400, cube_scene()))
        data[27:31] = struct.pack("<I", 10)
        self.assert_rejected("loop.fbx", bytes(data), "damaged FBX node")

    def test_face_index_out_of_range(self):
        doc, blob = gltf_document(CUBE_POS, CUBE_TRIS[:-1] + [42])
        write_gltf(self.path("idx.gltf"), doc, blob)
        with self.assertRaises(mc.ModelError) as ctx:
            mc.load(self.path("idx.gltf"))
        self.assertIn("vertex 42", str(ctx.exception))

    def test_nan_positions(self):
        self.assert_rejected("nan.obj", "v nan 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n", "NaN")

    def test_truncated_glb(self):
        doc, blob = gltf_document(CUBE_POS, CUBE_TRIS)
        write_glb(self.path("cut.glb"), doc, blob)
        with open(self.path("cut.glb"), "rb") as f:
            data = f.read()
        self.assert_rejected("cut2.glb", data[:-40], "truncated")

    def test_damaged_accessor_count(self):
        doc, blob = gltf_document(CUBE_POS, CUBE_TRIS)
        doc["accessors"][0]["count"] = 10**12
        write_gltf(self.path("count.gltf"), doc, blob)
        with self.assertRaises(mc.ModelError):
            mc.load(self.path("count.gltf"))

    def test_percent_encoded_external_uri(self):
        doc, blob = gltf_document(CUBE_POS, CUBE_TRIS)
        doc["buffers"] = [{"byteLength": len(blob), "uri": "my%20mesh.bin"}]
        self.write("my mesh.bin", blob)
        with open(self.path("ext.gltf"), "w") as f:
            json.dump(doc, f)
        self.assertEqual(mc.load(self.path("ext.gltf")).meshes[0].triangles, 12)

    def test_random_bytes_never_escape_as_tracebacks(self):
        import random
        rng = random.Random(7)
        seeds = {
            "fbx": fbx_binary(7500, cube_scene()),
            "glb": None,
            "obj": grid_obj(3).encode(),
            "fbx_ascii": ASCII_FBX.encode(),
        }
        doc, blob = gltf_document(CUBE_POS, CUBE_TRIS)
        write_glb(self.path("seed.glb"), doc, blob)
        with open(self.path("seed.glb"), "rb") as f:
            seeds["glb"] = f.read()
        for key, data in seeds.items():
            ext = key.split("_")[0]
            for _ in range(150):
                b = bytearray(data)
                for _ in range(rng.randint(1, 12)):
                    b[rng.randrange(len(b))] = rng.randrange(256)
                if rng.random() < 0.3:
                    b = b[: rng.randrange(1, len(b))]
                try:
                    model = mc.load(self.write(f"fuzz.{ext}", bytes(b)))
                    mc.check(model)
                except mc.ModelError:
                    pass


class KindTests(TempDirTest):
    def obj_named(self, names_and_quads: dict[str, int]) -> str:
        lines, v = [], 0
        for name, quads in names_and_quads.items():
            lines.append(f"o {name}")
            for q in range(quads):
                x = q * 2
                lines += [f"v {x} 0 0", f"v {x + 1} 0 0", f"v {x + 1} 1 0", f"v {x} 1 0", f"v {x} 0 1"]
                lines.append(f"f {v + 1} {v + 2} {v + 3} {v + 4}")
                lines.append(f"f {v + 1} {v + 2} {v + 5}")
                v += 5
        return "\n".join(lines) + "\n"

    def test_layered_needs_both_cages(self):
        model = mc.load(self.write("shirt.obj", self.obj_named({"Shirt": 2, "Shirt_InnerCage": 2})))
        msgs = [f.message for f in mc.check(model, "layered") if f.code == "MC008"]
        self.assertEqual(msgs, ["missing Shirt_OuterCage"])
        orphan = mc.load(self.write("hat.obj", self.obj_named({"Hat": 1, "Cap_OuterCage": 1})))
        self.assertIn("MC008", codes(mc.check(orphan, "prop")))

    def test_accessory_limit(self):
        model = mc.load(self.write("hat.obj", self.obj_named({"Hat": 1400})))  # 1400 * 3 = 4,200 tris
        self.assertIn("MC002", codes(mc.check(model, "accessory")))
        self.assertNotIn("MC002", codes(mc.check(model, "prop")))

    def test_character_body_groups(self):
        model = mc.load(self.write("body.obj", self.obj_named({"Head_Geo": 1400, "LeftHand_Geo": 10})))
        msgs = [f.message for f in mc.check(model, "character") if f.code == "MC003"]
        self.assertEqual(msgs, ["DynamicHead has 4,200 triangles; the body limit is 4,000"])


class ImageAndCliTests(TempDirTest):
    def test_image_headers(self):
        self.assertEqual(mc.image_info(png_header(300, 200)), ("png", 300, 200))
        self.assertEqual(mc.image_info(jpg_header(640, 480)), ("jpg", 640, 480))
        bmp = b"BM" + b"\x00" * 16 + struct.pack("<ii", 128, -64) + b"\x00" * 8
        self.assertEqual(mc.image_info(bmp), ("bmp", 128, 64))
        tga = bytes([0, 0, 2]) + b"\x00" * 9 + struct.pack("<HH", 256, 128) + bytes([32, 0])
        self.assertEqual(mc.image_info(tga), ("tga", 256, 128))
        self.assertEqual(mc.image_info(b"GIF89a" + struct.pack("<HH", 10, 20)), ("gif", 10, 20))
        self.assertIsNone(mc.image_info(b"not an image at all"))

    def run_cli(self, *argv):
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = mc.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_exit_codes_and_json(self):
        code, out, _ = self.run_cli(os.path.join(MODELS, "crate_roblox.fbx"), "--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["verdict"], "PASS")
        code, out, _ = self.run_cli(os.path.join(MODELS, "crate_blender_default.fbx"))
        self.assertEqual(code, 0)
        self.assertIn("verdict: WARN", out)
        code, _, _ = self.run_cli(os.path.join(MODELS, "crate_blender_default.fbx"), "--strict")
        self.assertEqual(code, 1)
        code, _, _ = self.run_cli(os.path.join(MODELS, "tail_rig_issues.fbx"))
        self.assertEqual(code, 1)
        code, _, err = self.run_cli(self.write("x.dae", "<collada/>"))
        self.assertEqual(code, 2)
        self.assertIn("unsupported extension", err)

    def test_reference_budget_table_matches_tool(self):
        with open(REFERENCE, encoding="utf-8") as f:
            text = f.read()
        block = re.search(r"<!-- budgets:start -->\n(.*?)\n<!-- budgets:end -->", text, re.S)
        self.assertIsNotNone(block, "model-specs.md needs the generated budget block")
        self.assertEqual(block.group(1).strip(), mc.budgets_markdown().strip(),
                         "run: python3 skills/cluau/scripts/model_check.py --print-budgets")


if __name__ == "__main__":
    unittest.main()
