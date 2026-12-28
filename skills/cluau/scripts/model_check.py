#!/usr/bin/env python3
"""model_check.py: check 3D model files against Roblox import limits and studio budgets.

Reads .fbx (binary 7.x and ASCII 7.x), .gltf, .glb and .obj files with the
Python standard library only, and reports for each mesh: triangles, vertices,
UV sets, materials, n-gons, open edges, bone influences and size in studs.
Textures (embedded or next to the file) are measured from their image headers.

Hard limits come from the Roblox Creator Docs (see references/model-specs.md).
Budgets are studio guidance for a mobile-first game, not Roblox limits: they
are tuned with --kind (what the asset is) and --genre (what game it is for).

Usage:
    model_check.py FILE [FILE ...] [--kind prop] [--genre simulator] [--json] [--strict]
    model_check.py --print-budgets

Exit code: 0 = no errors, 1 = errors (or warnings with --strict), 2 = a file could not be read.
"""
from __future__ import annotations

import argparse
import base64
import json
import math
import os
import struct
import sys
import urllib.parse
import zlib
from dataclasses import dataclass, field
from typing import Any, Iterable

# --------------------------------------------------------------------------------------
# Roblox limits (Creator Docs, verified 2026-12-27 @ creator-docs c8bbcdb)
# --------------------------------------------------------------------------------------
LIMITS = {
    "mesh_triangles": 20_000,  # art/modeling/specifications.md: per mesh
    "accessory_triangles": 4_000,  # rigid + layered accessory specifications
    "max_influences": 4,  # bones per vertex
    "uv_sets": 1,  # texture-specifications.md: single UV set
    "animations": 1,  # single animation track per export
    "texture_px": 4096,  # texture-specifications.md: up to 4096x4096
    "marketplace_texture_px": 2048,  # avatar items for the Marketplace
    "part_size_max": 2048.0,  # BasePart.Size per axis
    "part_size_min": 0.001,
    "editable_mesh_vertices": 60_000,  # EditableMesh limit (runtime meshes)
}

# Character body asset groups (avatar/character-bodies/specifications.md#triangle-budgets)
BODY_GROUPS: dict[str, tuple[int, tuple[str, ...]]] = {
    "DynamicHead": (4000, ("Head",)),
    "Torso": (1750, ("UpperTorso", "LowerTorso")),
    "LeftArm": (1248, ("LeftUpperArm", "LeftLowerArm", "LeftHand")),
    "RightArm": (1248, ("RightUpperArm", "RightLowerArm", "RightHand")),
    "LeftLeg": (1248, ("LeftUpperLeg", "LeftLowerLeg", "LeftFoot")),
    "RightLeg": (1248, ("RightUpperLeg", "RightLowerLeg", "RightFoot")),
}
BODY_TOTAL = 10_742
MAX_FBX_ARRAY_BYTES = 512 * 1024 * 1024  # an array bigger than this is a damaged length, not geometry
MAX_FBX_DEPTH = 64
MAX_ACCESSOR_COUNT = 50_000_000  # far past any importable mesh; bigger means a damaged count

SUPPORTED_IMAGES = {"png", "jpg", "tga", "bmp"}

# --------------------------------------------------------------------------------------
# Studio budgets (guidance). Keep in sync with references/model-specs.md (tested).
# --------------------------------------------------------------------------------------
KINDS: dict[str, dict[str, Any]] = {
    "prop": {"tris": 2_000, "meshes": 4, "texture": 512,
             "what": "Props players see up close: crates, furniture, pickups"},
    "kit": {"tris": 1_000, "meshes": 1, "texture": 1024,
            "what": "Modular environment pieces (walls, floors, trims) on a shared trim sheet"},
    "hero": {"tris": 10_000, "meshes": 8, "texture": 1024,
             "what": "Hero props, weapons, vehicles, bosses: the things players look at"},
    "character": {"tris": BODY_TOTAL, "meshes": 15, "texture": 1024,
                  "what": "R15 bodies and custom NPC/StarterCharacter rigs"},
    "accessory": {"tris": 4_000, "meshes": 1, "texture": 256,
                  "what": "Rigid accessories (hats, pets worn on the body)"},
    "layered": {"tris": 4_000, "meshes": 3, "texture": 512,
                "what": "Layered clothing (mesh + _InnerCage + _OuterCage)"},
    "foliage": {"tris": 800, "meshes": 2, "texture": 512,
                "what": "Trees, bushes, grass clumps (repeated hundreds of times)"},
}

GENRES: dict[str, dict[str, Any]] = {
    "obby": {"scale": 0.75, "scene_tris": 150_000, "draw_calls": 150,
             "why": "many platforms on screen, phones, fast camera"},
    "simulator": {"scale": 0.75, "scene_tris": 200_000, "draw_calls": 200,
                  "why": "crowded servers, pets and effects multiply every asset"},
    "tycoon": {"scale": 0.75, "scene_tris": 200_000, "draw_calls": 200,
               "why": "every plot repeats the same buildings"},
    "social": {"scale": 1.0, "scene_tris": 250_000, "draw_calls": 200,
               "why": "avatars dominate; keep the world light"},
    "shooter": {"scale": 1.0, "scene_tris": 300_000, "draw_calls": 250,
                "why": "weapons are seen up close; maps must stay readable"},
    "horror": {"scale": 1.25, "scene_tris": 300_000, "draw_calls": 250,
               "why": "tight indoor views and slow movement allow more detail"},
    "rpg": {"scale": 1.0, "scene_tris": 400_000, "draw_calls": 300,
            "why": "big worlds: StreamingEnabled + SLIM carry the distance"},
    "racing": {"scale": 1.0, "scene_tris": 300_000, "draw_calls": 250,
               "why": "vehicles are heroes; trackside props must be cheap"},
}

SEVERITY_ORDER = {"error": 0, "warn": 1, "info": 2}


# --------------------------------------------------------------------------------------
# Data model
# --------------------------------------------------------------------------------------
@dataclass
class Texture:
    name: str
    channel: str = "color"
    width: int | None = None
    height: int | None = None
    fmt: str | None = None
    embedded: bool = False
    path: str | None = None
    missing: bool = False


@dataclass
class Mesh:
    name: str
    triangles: int = 0
    vertices: int = 0
    faces: int = 0
    ngons: int = 0
    uv_sets: int = 0
    uv_min: tuple[float, float] | None = None
    uv_max: tuple[float, float] | None = None
    materials: int = 0
    open_edges: int = 0
    size: tuple[float, float, float] = (0.0, 0.0, 0.0)
    max_influences: int = 0
    skinned: bool = False
    root_influences: bool = False
    has_textures: bool = False


@dataclass
class Model:
    path: str
    fmt: str
    generator: str = ""
    meshes: list[Mesh] = field(default_factory=list)
    textures: list[Texture] = field(default_factory=list)
    bones: list[str] = field(default_factory=list)
    bone_scales: dict[str, tuple[float, float, float]] = field(default_factory=dict)
    animations: int = 0
    up_axis: str = "Y"
    unit_note: str = ""
    root_scale: float = 1.0
    size: tuple[float, float, float] = (0.0, 0.0, 0.0)
    notes: list[str] = field(default_factory=list)


@dataclass
class Finding:
    code: str
    severity: str
    message: str
    fix: str = ""
    mesh: str = ""


class ModelError(Exception):
    pass


# --------------------------------------------------------------------------------------
# Small math helpers (4x4 row-major matrices, column vectors)
# --------------------------------------------------------------------------------------
Mat = list[list[float]]


def identity() -> Mat:
    return [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]


def matmul(a: Mat, b: Mat) -> Mat:
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def translate(t: Iterable[float]) -> Mat:
    m = identity()
    m[0][3], m[1][3], m[2][3] = t
    return m


def scale_m(s: Iterable[float]) -> Mat:
    m = identity()
    m[0][0], m[1][1], m[2][2] = s
    return m


def rot_axis(axis: int, degrees: float) -> Mat:
    r = math.radians(degrees)
    c, s = math.cos(r), math.sin(r)
    m = identity()
    i, j = [(1, 2), (2, 0), (0, 1)][axis]
    m[i][i], m[i][j], m[j][i], m[j][j] = c, -s, s, c
    return m


def euler(angles: Iterable[float], order: str = "XYZ") -> Mat:
    """FBX euler: rotation applied in `order` (first letter first)."""
    a = list(angles)
    m = identity()
    for letter in order:
        axis = "XYZ".index(letter)
        m = matmul(rot_axis(axis, a[axis]), m)
    return m


def quat(q: list[float]) -> Mat:
    x, y, z, w = q
    m = identity()
    m[0][0:3] = [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)]
    m[1][0:3] = [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)]
    m[2][0:3] = [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]
    return m


def apply(m: Mat, p: tuple[float, float, float]) -> tuple[float, float, float]:
    x, y, z = p
    return (
        m[0][0] * x + m[0][1] * y + m[0][2] * z + m[0][3],
        m[1][0] * x + m[1][1] * y + m[1][2] * z + m[1][3],
        m[2][0] * x + m[2][1] * y + m[2][2] * z + m[2][3],
    )


def extent(points: Iterable[tuple[float, float, float]]) -> tuple[tuple[float, ...], tuple[float, ...]] | None:
    lo = [math.inf] * 3
    hi = [-math.inf] * 3
    any_point = False
    for p in points:
        any_point = True
        for i in range(3):
            if p[i] < lo[i]:
                lo[i] = p[i]
            if p[i] > hi[i]:
                hi[i] = p[i]
    if not any_point:
        return None
    return tuple(lo), tuple(hi)


def size_of(box: tuple[tuple[float, ...], tuple[float, ...]] | None) -> tuple[float, float, float]:
    if box is None:
        return (0.0, 0.0, 0.0)
    lo, hi = box
    return (hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2])


def merge_boxes(boxes: list[tuple[tuple[float, ...], tuple[float, ...]]]):
    if not boxes:
        return None
    lo = [min(b[0][i] for b in boxes) for i in range(3)]
    hi = [max(b[1][i] for b in boxes) for i in range(3)]
    return tuple(lo), tuple(hi)


def open_edge_count(positions: list[tuple[float, float, float]], polygons: list[list[int]]) -> int:
    """Edges used by exactly one face, after welding vertices at the same position."""
    weld: dict[tuple[int, int, int], int] = {}
    ids = []
    for p in positions:
        if not all(math.isfinite(c) for c in p):
            raise ModelError("mesh has NaN/infinite vertex positions — Studio rejects it; apply transforms and re-export")
        key = (round(p[0] * 1e4), round(p[1] * 1e4), round(p[2] * 1e4))
        ids.append(weld.setdefault(key, len(weld)))
    counts: dict[tuple[int, int], int] = {}
    count = len(ids)
    for poly in polygons:
        n = len(poly)
        for index in poly:
            if not 0 <= index < count:
                raise ModelError(f"a face uses vertex {index} but the mesh has {count} vertices — damaged export")
        for k in range(n):
            a, b = ids[poly[k]], ids[poly[(k + 1) % n]]
            if a == b:
                continue
            e = (a, b) if a < b else (b, a)
            counts[e] = counts.get(e, 0) + 1
    return sum(1 for c in counts.values() if c == 1)


# --------------------------------------------------------------------------------------
# Image headers
# --------------------------------------------------------------------------------------
def image_info(data: bytes) -> tuple[str, int, int] | None:
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        w, h = struct.unpack(">II", data[16:24])
        return "png", w, h
    if data[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            seg_len = struct.unpack(">H", data[i + 2:i + 4])[0]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                return "jpg", w, h
            i += 2 + seg_len
        return "jpg", 0, 0
    if data[:2] == b"BM" and len(data) >= 26:
        w, h = struct.unpack("<ii", data[18:26])
        return "bmp", abs(w), abs(h)
    if data[:6] in (b"GIF87a", b"GIF89a"):
        w, h = struct.unpack("<HH", data[6:10])
        return "gif", w, h
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp", 0, 0
    if data[:12] == b"\xabKTX 20\xbb\r\n\x1a\n":
        w, h = struct.unpack("<II", data[20:28])
        return "ktx2", w, h
    if data[:4] == b"DDS ":
        h, w = struct.unpack("<II", data[12:20])
        return "dds", w, h
    if len(data) >= 18 and data[2] in (1, 2, 3, 9, 10, 11) and data[1] in (0, 1):
        w, h = struct.unpack("<HH", data[12:16])
        if 0 < w <= 16384 and 0 < h <= 16384:
            return "tga", w, h
    return None


def resolve_texture_path(base_dir: str, raw: str) -> str | None:
    raw = raw.replace("\\", "/")
    candidates = [raw, os.path.join(base_dir, raw), os.path.join(base_dir, os.path.basename(raw))]
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return None


def fill_texture_from_file(tex: Texture, base_dir: str, raw: str) -> None:
    tex.path = raw
    found = resolve_texture_path(base_dir, raw) if raw else None
    if not found:
        tex.missing = True
        tex.fmt = os.path.splitext(raw)[1].lstrip(".").lower().replace("jpeg", "jpg") or None
        return
    with open(found, "rb") as f:
        info = image_info(f.read(1 << 16))
    if info:
        tex.fmt, tex.width, tex.height = info


# --------------------------------------------------------------------------------------
# OBJ
# --------------------------------------------------------------------------------------
def read_obj(path: str) -> Model:
    model = Model(path=path, fmt="OBJ")
    base = os.path.dirname(path)
    positions: list[tuple[float, float, float]] = []
    uvs: list[tuple[float, float]] = []
    mtllibs: list[str] = []
    objects: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    def start(name: str) -> dict[str, Any]:
        obj = {"name": name, "faces": [], "uv_refs": [], "mats": set()}
        objects.append(obj)
        return obj

    with open(path, "rb") as fb:
        raw_bytes = fb.read()
    if raw_bytes[:2] in (b"\xfe\xff", b"\xff\xfe"):
        text = raw_bytes.decode("utf-16", "replace")
    else:
        text = raw_bytes.decode("utf-8", "replace")
    for line_no, line in enumerate(text.splitlines(), 1):
        try:
            if line.startswith("#"):
                if not model.generator and "blender" in line.lower():
                    model.generator = line[1:].strip()
                continue
            parts = line.split()
            if not parts:
                continue
            tag = parts[0]
            if tag == "v" and len(parts) >= 4:
                positions.append((float(parts[1]), float(parts[2]), float(parts[3])))
            elif tag == "vt" and len(parts) >= 2:
                uvs.append((float(parts[1]), float(parts[2]) if len(parts) > 2 else 0.0))
            elif tag in ("o", "g") and len(parts) >= 2:
                if current is None or current["faces"] or tag == "o":
                    current = start(" ".join(parts[1:]))
                else:
                    current["name"] = " ".join(parts[1:])
            elif tag == "usemtl":
                if current is None:
                    current = start(os.path.splitext(os.path.basename(path))[0])
                current["mats"].add(" ".join(parts[1:]))
            elif tag == "mtllib":
                mtllibs.append(" ".join(parts[1:]))
            elif tag == "f":
                if current is None:
                    current = start(os.path.splitext(os.path.basename(path))[0])
                poly = []
                uvref = []
                for token in parts[1:]:
                    bits = token.split("/")
                    vi = int(bits[0])
                    poly.append(vi - 1 if vi > 0 else len(positions) + vi)
                    if len(bits) > 1 and bits[1]:
                        ti = int(bits[1])
                        uvref.append(ti - 1 if ti > 0 else len(uvs) + ti)
                current["faces"].append(poly)
                current["uv_refs"].extend(uvref)
        except (ValueError, IndexError) as exc:
            raise ModelError(f"line {line_no}: cannot parse {line.strip()[:40]!r}") from exc

    for obj in objects:
        if not obj["faces"]:
            continue
        used = sorted({i for poly in obj["faces"] for i in poly})
        mesh = Mesh(name=obj["name"])
        mesh.faces = len(obj["faces"])
        mesh.triangles = sum(max(len(p) - 2, 0) for p in obj["faces"])
        mesh.ngons = sum(1 for p in obj["faces"] if len(p) > 4)
        mesh.vertices = len(used)
        mesh.materials = max(len(obj["mats"]), 1 if obj["mats"] else 0)
        if obj["uv_refs"]:
            mesh.uv_sets = 1
            us = [uvs[i] for i in obj["uv_refs"] if 0 <= i < len(uvs)]
            if us:
                mesh.uv_min = (min(u for u, _ in us), min(v for _, v in us))
                mesh.uv_max = (max(u for u, _ in us), max(v for _, v in us))
        mesh.open_edges = open_edge_count(positions, obj["faces"])
        box = extent(positions[i] for i in used)
        mesh.size = size_of(box)
        obj["box"] = box
        model.meshes.append(mesh)
    model.size = size_of(merge_boxes([o["box"] for o in objects if o.get("box")]))

    keys = {"map_kd": "color", "map_bump": "normal", "bump": "normal", "norm": "normal",
            "map_pr": "roughness", "map_pm": "metalness", "map_ke": "emissive", "map_d": "alpha"}
    for lib in mtllibs:
        lib_path = resolve_texture_path(base, lib)
        if not lib_path:
            model.notes.append(f"material library {lib} not found next to the file")
            continue
        with open(lib_path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                parts = line.split()
                if len(parts) >= 2 and parts[0].lower() in keys:
                    raw = parts[-1]
                    tex = Texture(name=os.path.basename(raw), channel=keys[parts[0].lower()])
                    fill_texture_from_file(tex, os.path.dirname(lib_path), raw)
                    model.textures.append(tex)
    if model.textures:
        for m in model.meshes:
            m.has_textures = True
    model.unit_note = "OBJ has no units: 1 file unit = 1 stud with Scale Unit = Stud"
    return model


# --------------------------------------------------------------------------------------
# glTF / GLB
# --------------------------------------------------------------------------------------
COMPONENT = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}


class Gltf:
    def __init__(self, path: str):
        self.path = path
        self.base = os.path.dirname(path)
        with open(path, "rb") as f:
            raw = f.read()
        self.bin_chunk: bytes | None = None
        if raw[:4] == b"glTF":
            version, length = struct.unpack("<II", raw[4:12])
            if version != 2:
                raise ModelError(f"GLB version {version} is not supported (need glTF 2.0)")
            off = 12
            doc = None
            if length > len(raw):
                raise ModelError(f"GLB header says {length:,} bytes but the file has {len(raw):,} — truncated upload?")
            while off + 8 <= length:
                clen, ctype = struct.unpack("<II", raw[off:off + 8])
                chunk = raw[off + 8:off + 8 + clen]
                if ctype == 0x4E4F534A:
                    try:
                        doc = json.loads(chunk.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                        raise ModelError(f"GLB JSON chunk is damaged: {exc}") from exc
                elif ctype == 0x004E4942:
                    self.bin_chunk = chunk
                off += 8 + clen
            if doc is None:
                raise ModelError("GLB has no JSON chunk")
            self.doc = doc
            self.fmt = "GLB"
        else:
            try:
                self.doc = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ModelError(f"not a glTF JSON file: {exc}") from exc
            self.fmt = "glTF"
        if not str(self.doc.get("asset", {}).get("version", "")).startswith("2"):
            raise ModelError("only glTF 2.0 is supported")
        self._buffers: dict[int, bytes] = {}

    def buffer(self, index: int) -> bytes:
        if index in self._buffers:
            return self._buffers[index]
        b = self.doc["buffers"][index]
        uri = b.get("uri")
        if uri is None:
            if self.bin_chunk is None:
                raise ModelError("buffer without uri and no GLB BIN chunk")
            data = self.bin_chunk
        elif uri.startswith("data:"):
            data = base64.b64decode(uri.split(",", 1)[1])
        else:
            p = os.path.join(self.base, urllib.parse.unquote(uri))  # glTF URIs are percent-encoded ("my%20mesh.bin")
            if not os.path.isfile(p):
                raise ModelError(f"external buffer {uri} not found next to the .gltf")
            with open(p, "rb") as f:
                data = f.read()
        self._buffers[index] = data
        return data

    def view_bytes(self, view_index: int) -> tuple[bytes, int, int | None]:
        v = self.doc["bufferViews"][view_index]
        data = self.buffer(v["buffer"])
        off = v.get("byteOffset", 0)
        return data[off:off + v["byteLength"]], 0, v.get("byteStride")

    def accessor(self, index: int) -> list[tuple]:
        a = self.doc["accessors"][index]
        count = a["count"]
        if not isinstance(count, int) or not 0 <= count <= MAX_ACCESSOR_COUNT:
            raise ModelError(f"accessor {index} has count {count!r} — damaged file")
        fmt, size = COMPONENT[a["componentType"]]
        width = WIDTH[a["type"]]
        if "bufferView" not in a:
            values = [tuple([0] * width) for _ in range(count)]
        else:
            data, _, stride = self.view_bytes(a["bufferView"])
            off = a.get("byteOffset", 0)
            elem = size * width
            stride = stride or elem
            unpack = struct.Struct("<" + fmt * width).unpack_from
            values = [unpack(data, off + i * stride) for i in range(count)]
        sparse = a.get("sparse")
        if sparse:
            idx_fmt, idx_size = COMPONENT[sparse["indices"]["componentType"]]
            idata, _, _ = self.view_bytes(sparse["indices"]["bufferView"])
            ioff = sparse["indices"].get("byteOffset", 0)
            vdata, _, _ = self.view_bytes(sparse["values"]["bufferView"])
            voff = sparse["values"].get("byteOffset", 0)
            unpack = struct.Struct("<" + fmt * width).unpack_from
            for k in range(sparse["count"]):
                target = struct.unpack_from("<" + idx_fmt, idata, ioff + k * idx_size)[0]
                values[target] = unpack(vdata, voff + k * size * width)
        if a.get("normalized") and fmt != "f":
            scale = float((1 << (8 * size - (1 if fmt.islower() else 0))) - 1)
            values = [tuple(max(c / scale, -1.0) for c in v) for v in values]
        return values

    def image_bytes(self, image: dict) -> tuple[bytes | None, bool, str | None]:
        if "bufferView" in image:
            data, _, _ = self.view_bytes(image["bufferView"])
            return data, True, None
        uri = image.get("uri", "")
        if uri.startswith("data:"):
            return base64.b64decode(uri.split(",", 1)[1]), True, None
        p = resolve_texture_path(self.base, urllib.parse.unquote(uri)) if uri else None
        if not p:
            return None, False, uri
        with open(p, "rb") as f:
            return f.read(1 << 16), False, uri


def node_matrix(node: dict) -> Mat:
    if "matrix" in node:
        m = node["matrix"]
        return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
    t = translate(node.get("translation", [0, 0, 0]))
    r = quat(node.get("rotation", [0, 0, 0, 1]))
    s = scale_m(node.get("scale", [1, 1, 1]))
    return matmul(t, matmul(r, s))


def read_gltf(path: str) -> Model:
    g = Gltf(path)
    doc = g.doc
    model = Model(path=path, fmt=g.fmt, generator=doc.get("asset", {}).get("generator", ""))
    model.unit_note = "glTF is in meters by spec: 1 unit = 1 stud with Scale Unit = Stud"
    nodes = doc.get("nodes", [])
    parent: dict[int, int] = {}
    for i, n in enumerate(nodes):
        for c in n.get("children", []):
            parent[c] = i
    world_cache: dict[int, Mat] = {}

    def world(i: int) -> Mat:
        if i not in world_cache:
            local = node_matrix(nodes[i])
            world_cache[i] = matmul(world(parent[i]), local) if i in parent else local
        return world_cache[i]

    # skins: bones, root joints, leaf bones
    joint_nodes: set[int] = set()
    root_joint_index: dict[int, set[int]] = {}
    for si, skin in enumerate(doc.get("skins", [])):
        joints = skin.get("joints", [])
        joint_nodes.update(joints)
        jset = set(joints)
        root_joint_index[si] = {k for k, j in enumerate(joints) if parent.get(j) not in jset}
    for j in sorted(joint_nodes):
        name = nodes[j].get("name", f"joint{j}")
        model.bones.append(name)
        model.bone_scales[name] = tuple(nodes[j].get("scale", [1, 1, 1]))
    model.animations = len(doc.get("animations", []))

    # textures per material
    textured_materials: set[int] = set()
    channel_keys = [("pbrMetallicRoughness", "baseColorTexture", "color"),
                    ("pbrMetallicRoughness", "metallicRoughnessTexture", "metal/rough"),
                    (None, "normalTexture", "normal"), (None, "emissiveTexture", "emissive"),
                    (None, "occlusionTexture", "occlusion")]
    seen_images: set[int] = set()
    textures = doc.get("textures", [])
    images = doc.get("images", [])
    for mi, mat in enumerate(doc.get("materials", [])):
        for group, key, channel in channel_keys:
            holder = mat.get(group, {}) if group else mat
            ref = holder.get(key)
            if not ref or ref.get("index") is None or ref["index"] >= len(textures):
                continue
            textured_materials.add(mi)
            tex_def = textures[ref["index"]]
            src = tex_def.get("source")
            if src is None:
                for ext in tex_def.get("extensions", {}).values():
                    src = ext.get("source", src)
            if src is None or src in seen_images or src >= len(images):
                continue
            seen_images.add(src)
            image = images[src]
            tex = Texture(name=image.get("name") or image.get("uri") or f"image{src}", channel=channel)
            data, embedded, uri = g.image_bytes(image)
            tex.embedded = embedded
            tex.path = uri
            if data is None:
                tex.missing = True
            else:
                info = image_info(data)
                if info:
                    tex.fmt, tex.width, tex.height = info
            model.textures.append(tex)

    boxes = []
    for ni, node in enumerate(nodes):
        if "mesh" not in node:
            continue
        mdef = doc["meshes"][node["mesh"]]
        mesh = Mesh(name=node.get("name") or mdef.get("name") or f"mesh{ni}")
        mats: set[int] = set()
        positions_all: list[tuple[float, float, float]] = []
        polygons: list[list[int]] = []
        uv_lo = [math.inf, math.inf]
        uv_hi = [-math.inf, -math.inf]
        m = world(ni)
        for prim in mdef.get("primitives", []):
            attrs = prim.get("attributes", {})
            if "POSITION" not in attrs:
                continue
            mode = prim.get("mode", 4)
            pos = g.accessor(attrs["POSITION"])
            base = len(positions_all)
            positions_all.extend(apply(m, p) for p in pos)
            mesh.vertices += len(pos)
            idx = [i[0] for i in g.accessor(prim["indices"])] if "indices" in prim else list(range(len(pos)))
            tris: list[list[int]] = []
            if mode == 4:
                tris = [[base + idx[k], base + idx[k + 1], base + idx[k + 2]] for k in range(0, len(idx) - 2, 3)]
            elif mode == 5:
                tris = [[base + idx[k], base + idx[k + 1], base + idx[k + 2]] for k in range(len(idx) - 2)]
            elif mode == 6:
                tris = [[base + idx[0], base + idx[k], base + idx[k + 1]] for k in range(1, len(idx) - 1)]
            mesh.triangles += len(tris)
            polygons.extend(tris)
            if "material" in prim:
                mats.add(prim["material"])
                if prim["material"] in textured_materials:
                    mesh.has_textures = True
            uv_keys = [k for k in attrs if k.startswith("TEXCOORD_")]
            mesh.uv_sets = max(mesh.uv_sets, len(uv_keys))
            if "TEXCOORD_0" in attrs:
                for u, v in g.accessor(attrs["TEXCOORD_0"]):
                    uv_lo[0], uv_lo[1] = min(uv_lo[0], u), min(uv_lo[1], v)
                    uv_hi[0], uv_hi[1] = max(uv_hi[0], u), max(uv_hi[1], v)
            weight_sets = sorted(k for k in attrs if k.startswith("WEIGHTS_"))
            if weight_sets:
                mesh.skinned = True
                per_vertex = [0] * len(pos)
                joint_sets = sorted(k for k in attrs if k.startswith("JOINTS_"))
                roots = root_joint_index.get(node.get("skin", -1), set())
                for wkey, jkey in zip(weight_sets, joint_sets):
                    weights = g.accessor(attrs[wkey])
                    joints = g.accessor(attrs[jkey])
                    for vi, (ws, js) in enumerate(zip(weights, joints)):
                        for w, j in zip(ws, js):
                            if w > 1e-4:
                                per_vertex[vi] += 1
                                if j in roots and len(roots) == 1 and len(model.bones) > 1:
                                    mesh.root_influences = True
                mesh.max_influences = max(mesh.max_influences, max(per_vertex, default=0))
        mesh.faces = len(polygons)
        mesh.materials = len(mats)
        if uv_lo[0] != math.inf:
            mesh.uv_min = (uv_lo[0], uv_lo[1])
            mesh.uv_max = (uv_hi[0], uv_hi[1])
        mesh.open_edges = open_edge_count(positions_all, polygons)
        box = extent(positions_all)
        mesh.size = size_of(box)
        if box:
            boxes.append(box)
        model.meshes.append(mesh)
    model.size = size_of(merge_boxes(boxes))
    return model


# --------------------------------------------------------------------------------------
# FBX (binary + ASCII, version 7.x) -> generic node tree
# --------------------------------------------------------------------------------------
@dataclass
class FNode:
    name: str
    props: list[Any]
    children: list["FNode"]

    def child(self, name: str) -> "FNode | None":
        for c in self.children:
            if c.name == name:
                return c
        return None

    def all(self, name: str) -> list["FNode"]:
        return [c for c in self.children if c.name == name]


def _fbx_binary(data: bytes) -> tuple[int, list[FNode]]:
    version = struct.unpack_from("<I", data, 23)[0]
    if data[20:23] != b"\x00\x1a\x00" or not 6000 <= version < 10000:
        raise ModelError("damaged binary FBX header (was the file transferred as text?)")
    wide = version >= 7500
    head = struct.Struct("<QQQ" if wide else "<III")
    null_len = head.size + 1
    arrays = {b"f": ("f", 4), b"d": ("d", 8), b"l": ("q", 8), b"i": ("i", 4), b"b": ("b", 1), b"c": ("B", 1)}

    def read_prop(off: int) -> tuple[Any, int]:
        t = data[off:off + 1]
        off += 1
        if t == b"Y":
            return struct.unpack_from("<h", data, off)[0], off + 2
        if t == b"C":
            return bool(data[off]), off + 1
        if t == b"I":
            return struct.unpack_from("<i", data, off)[0], off + 4
        if t == b"F":
            return struct.unpack_from("<f", data, off)[0], off + 4
        if t == b"D":
            return struct.unpack_from("<d", data, off)[0], off + 8
        if t == b"L":
            return struct.unpack_from("<q", data, off)[0], off + 8
        if t in (b"S", b"R"):
            n = struct.unpack_from("<I", data, off)[0]
            raw = data[off + 4:off + 4 + n]
            return (raw.decode("utf-8", "replace") if t == b"S" else raw), off + 4 + n
        if t in arrays:
            count, encoding, clen = struct.unpack_from("<III", data, off)
            off += 12
            if off + clen > len(data):
                raise ModelError(f"FBX array at byte {off - 13} runs past the end of the file (truncated upload?)")
            code, width = arrays[t]
            want = count * width
            if want > MAX_FBX_ARRAY_BYTES:
                raise ModelError(f"FBX array at byte {off - 13} claims {count:,} values — damaged file")
            blob = data[off:off + clen]
            if encoding == 1:
                inflater = zlib.decompressobj()
                blob = inflater.decompress(blob, want + 1)  # never inflate more than the header promises
            elif encoding != 0:
                raise ModelError(f"FBX array at byte {off - 13} has unknown encoding {encoding}")
            if len(blob) != want:
                raise ModelError(f"FBX array at byte {off - 13} holds {len(blob)} bytes, header says {want} — damaged file")
            return list(struct.unpack(f"<{count}{code}", blob)), off + clen
        raise ModelError(f"unknown FBX property type {t!r} at byte {off - 1}")

    def read_node(off: int, depth: int = 0) -> tuple[FNode | None, int]:
        end, nprops, _plen = head.unpack_from(data, off)
        if end == 0:
            return None, off + null_len
        if end <= off or end > len(data) or depth > MAX_FBX_DEPTH:
            raise ModelError(f"damaged FBX node at byte {off} (bad end offset or nesting)")
        name_len = data[off + head.size]
        name = data[off + head.size + 1:off + head.size + 1 + name_len].decode("ascii", "replace")
        p = off + head.size + 1 + name_len
        props = []
        for _ in range(nprops):
            value, p = read_prop(p)
            props.append(value)
        children = []
        while p < end:
            child, p = read_node(p, depth + 1)
            if child is None:
                break
            children.append(child)
        return FNode(name, props, children), end

    nodes = []
    off = 27
    while off < len(data) - null_len:
        node, off = read_node(off)
        if node is None:
            break
        nodes.append(node)
    return version, nodes


def _fbx_ascii(text: str) -> tuple[int, list[FNode]]:
    tokens: list[tuple[str, Any]] = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch in " \t\r\n,":
            i += 1
        elif ch == ";":
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif ch == '"':
            j = text.find('"', i + 1)
            if j < 0:  # unterminated string (truncated file): find() → -1 would restart at byte 0 forever
                raise ModelError(f"ASCII FBX ends inside a quoted string (byte {i}) — the file is truncated")
            tokens.append(("str", text[i + 1:j]))
            i = j + 1
        elif ch in "{}":
            tokens.append((ch, ch))
            i += 1
        elif ch == "*":
            j = i + 1
            while j < n and text[j].isdigit():
                j += 1
            if j == i + 1:
                raise ModelError(f"ASCII FBX array marker '*' without a count at byte {i}")
            tokens.append(("count", int(text[i + 1:j])))
            i = j
        else:
            j = i
            while j < n and text[j] not in ' \t\r\n,{}";':
                j += 1
            word = text[i:j]
            if word.endswith(":"):
                tokens.append(("key", word[:-1]))
            else:
                try:
                    tokens.append(("num", int(word)))
                except ValueError:
                    try:
                        tokens.append(("num", float(word)))
                    except ValueError:
                        tokens.append(("word", word))
            i = j

    pos = 0

    def parse_block() -> list[FNode]:
        nonlocal pos
        out: list[FNode] = []
        while pos < len(tokens):
            kind, value = tokens[pos]
            if kind == "}":
                pos += 1
                return out
            if kind != "key":
                pos += 1
                continue
            pos += 1
            props: list[Any] = []
            node = FNode(value, props, [])
            while pos < len(tokens) and tokens[pos][0] in ("str", "num", "word", "count"):
                if tokens[pos][0] != "count":
                    props.append(tokens[pos][1])
                pos += 1
            if pos < len(tokens) and tokens[pos][0] == "{":
                pos += 1
                node.children = parse_block()
                a = node.child("a")
                if a is not None:  # array payload: Name: *N { a: v, v, ... }
                    node.props = [a.props]
            out.append(node)
        return out

    nodes = parse_block()
    version = 7400
    header = next((nd for nd in nodes if nd.name == "FBXHeaderExtension"), None)
    if header and header.child("FBXVersion") and header.child("FBXVersion").props:
        version = int(header.child("FBXVersion").props[0])
    return version, nodes


def props70(node: FNode | None) -> dict[str, list[Any]]:
    out: dict[str, list[Any]] = {}
    if node is None:
        return out
    block = node.child("Properties70")
    if block is None:
        return out
    for p in block.all("P"):
        if p.props:
            out[str(p.props[0])] = p.props[4:]
    return out


def fbx_name(value: Any) -> tuple[str, str]:
    s = value if isinstance(value, str) else str(value)
    if "\x00\x01" in s:
        name, cls = s.split("\x00\x01", 1)
        return name, cls
    if "::" in s:
        cls, name = s.split("::", 1)
        return name, cls
    return s, ""


def read_fbx(path: str) -> Model:
    with open(path, "rb") as f:
        data = f.read()
    if data[:20] == b"Kaydara FBX Binary  ":
        version, roots = _fbx_binary(data)
        kind = "binary"
    else:
        text = data.decode("utf-8", "replace")
        if "FBXHeaderExtension" not in text[:4000]:
            raise ModelError("not an FBX file (no binary magic or ASCII header)")
        version, roots = _fbx_ascii(text)
        kind = "ASCII"
    if version < 7000:
        raise ModelError(f"FBX {version / 1000:.1f} is too old: re-export as FBX 7.4 or newer")
    model = Model(path=path, fmt=f"FBX {version / 1000:.1f} {kind}")
    top = {n.name: n for n in roots}
    creator = top.get("Creator")
    if creator and creator.props:
        model.generator = str(creator.props[0])
    gs = props70(top.get("GlobalSettings"))
    up = int(gs.get("UpAxis", [1])[0]) if gs.get("UpAxis") else 1
    model.up_axis = "XYZ"[up] if 0 <= up <= 2 else "Y"
    unit = float(gs.get("UnitScaleFactor", [1.0])[0]) if gs.get("UnitScaleFactor") else 1.0
    model.unit_note = f"UnitScaleFactor {unit:g}; size assumes the Importer's default Scale Unit = Stud"

    objects: dict[int, FNode] = {}
    objs = top.get("Objects")
    for o in objs.children if objs else []:
        if o.props and isinstance(o.props[0], int):
            objects[o.props[0]] = o
        elif o.props:  # ASCII 7.x keeps numeric ids as the first property too
            try:
                objects[int(o.props[0])] = o
            except (TypeError, ValueError):
                pass
    children: dict[int, list[tuple[int, str]]] = {}
    parent: dict[int, int] = {}
    conns = top.get("Connections")
    for c in conns.all("C") if conns else []:
        if len(c.props) < 3:
            continue
        ctype, child_id, parent_id = c.props[0], int(c.props[1]), int(c.props[2])
        prop = str(c.props[3]) if len(c.props) > 3 else ""
        children.setdefault(parent_id, []).append((child_id, prop))
        if (ctype == "OO" and child_id in objects and objects[child_id].name == "Model"
                and (parent_id == 0 or (parent_id in objects and objects[parent_id].name == "Model"))):
            parent[child_id] = parent_id

    def is_model(oid: int) -> bool:
        return oid in objects and objects[oid].name == "Model"

    def model_type(oid: int) -> str:
        o = objects[oid]
        return str(o.props[2]) if len(o.props) > 2 else ""

    local_cache: dict[int, Mat] = {}

    def local(oid: int) -> Mat:
        if oid in local_cache:
            return local_cache[oid]
        p = props70(objects[oid])
        t = p.get("Lcl Translation", [0, 0, 0])[:3]
        r = p.get("Lcl Rotation", [0, 0, 0])[:3]
        s = p.get("Lcl Scaling", [1, 1, 1])[:3]
        pre = p.get("PreRotation", [0, 0, 0])[:3]
        post = p.get("PostRotation", [0, 0, 0])[:3]
        order = ["XYZ", "XZY", "YZX", "YXZ", "ZXY", "ZYX"][int(p.get("RotationOrder", [0])[0] or 0) % 6]
        rot = matmul(euler(pre), matmul(euler(r, order), transpose3(euler(post))))
        m = matmul(translate(t), matmul(rot, scale_m(s)))
        local_cache[oid] = m
        return m

    def world(oid: int) -> Mat:
        m = local(oid)
        p = parent.get(oid)
        guard = 0
        while p is not None and is_model(p) and guard < 256:
            m = matmul(local(p), m)
            p = parent.get(p)
            guard += 1
        return m

    def connected(oid: int, kind: str) -> list[int]:
        return [cid for cid, _ in children.get(oid, []) if cid in objects and objects[cid].name == kind]

    # bones
    limbs = [oid for oid in objects if is_model(oid) and model_type(oid) == "LimbNode"]
    limb_set = set(limbs)
    for oid in limbs:
        name = fbx_name(objects[oid].props[1])[0]
        model.bones.append(name)
        s = props70(objects[oid]).get("Lcl Scaling", [1, 1, 1])[:3]
        model.bone_scales[name] = tuple(float(x) for x in s)
    root_limbs = {oid for oid in limbs if parent.get(oid) not in limb_set}
    model.animations = sum(1 for o in objects.values() if o.name == "AnimationStack")

    # textures: Material <- Texture <- Video
    channel_of = {"DiffuseColor": "color", "NormalMap": "normal", "Bump": "normal", "SpecularColor": "specular",
                  "ShininessExponent": "roughness", "ReflectionFactor": "metalness", "EmissiveColor": "emissive",
                  "TransparentColor": "alpha", "EmissiveFactor": "emissive"}
    textured_materials: set[int] = set()
    seen_tex: set[int] = set()
    base_dir = os.path.dirname(path)
    for mid, mat in objects.items():
        if mat.name != "Material":
            continue
        for tid, prop in children.get(mid, []):
            if tid not in objects or objects[tid].name != "Texture" or tid in seen_tex:
                continue
            seen_tex.add(tid)
            textured_materials.add(mid)
            tnode = objects[tid]
            tex = Texture(name=fbx_name(tnode.props[1])[0], channel=channel_of.get(prop, prop or "color"))
            videos = connected(tid, "Video")
            content = None
            filename = ""
            for vid in videos:
                v = objects[vid]
                cnode = v.child("Content")
                if cnode and cnode.props and isinstance(cnode.props[0], (bytes, bytearray)) and cnode.props[0]:
                    content = bytes(cnode.props[0])
                elif cnode and cnode.props:
                    raw = cnode.props[0] if not isinstance(cnode.props[0], list) else "".join(
                        str(x) for x in cnode.props[0])
                    if isinstance(raw, str) and len(raw) > 16:
                        try:
                            content = base64.b64decode(raw)
                        except ValueError:
                            content = None
                for key in ("RelativeFilename", "FileName", "Filename"):
                    fn = v.child(key)
                    if fn and fn.props and not filename:
                        filename = str(fn.props[0])
            if not filename:
                for key in ("RelativeFilename", "FileName"):
                    fn = tnode.child(key)
                    if fn and fn.props and not filename:
                        filename = str(fn.props[0])
            if filename:
                tex.name = os.path.basename(filename.replace("\\", "/")) or tex.name
            if content:
                tex.embedded = True
                tex.path = filename or None
                info = image_info(content)
                if info:
                    tex.fmt, tex.width, tex.height = info
            else:
                fill_texture_from_file(tex, base_dir, filename)
            model.textures.append(tex)

    # meshes
    boxes = []
    for oid in objects:
        if not is_model(oid) or model_type(oid) != "Mesh":
            continue
        geoms = [g for g in connected(oid, "Geometry") if len(objects[g].props) < 3 or objects[g].props[2] == "Mesh"]
        if not geoms:
            continue
        geo = objects[geoms[0]]
        mesh = Mesh(name=fbx_name(objects[oid].props[1])[0])
        vnode = geo.child("Vertices")
        inode = geo.child("PolygonVertexIndex")
        verts_flat = list(vnode.props[0]) if vnode and vnode.props else []
        pvi = list(inode.props[0]) if inode and inode.props else []
        points = [(float(verts_flat[k]), float(verts_flat[k + 1]), float(verts_flat[k + 2]))
                  for k in range(0, len(verts_flat) - 2, 3)]
        polygons: list[list[int]] = []
        poly: list[int] = []
        for v in pvi:
            v = int(v)
            if v < 0:
                poly.append(~v)
                polygons.append(poly)
                poly = []
            else:
                poly.append(v)
        mesh.vertices = len(points)
        mesh.faces = len(polygons)
        mesh.triangles = sum(max(len(p) - 2, 0) for p in polygons)
        mesh.ngons = sum(1 for p in polygons if len(p) > 4)
        uv_layers = geo.all("LayerElementUV")
        mesh.uv_sets = len(uv_layers)
        if uv_layers:
            uvn = uv_layers[0].child("UV")
            uvs = list(uvn.props[0]) if uvn and uvn.props else []
            idxn = uv_layers[0].child("UVIndex")
            used = list(idxn.props[0]) if idxn and idxn.props else list(range(len(uvs) // 2))
            us = [(uvs[2 * i], uvs[2 * i + 1]) for i in used if 0 <= 2 * i + 1 < len(uvs)]
            if us:
                mesh.uv_min = (min(u for u, _ in us), min(v for _, v in us))
                mesh.uv_max = (max(u for u, _ in us), max(v for _, v in us))
        model_mats = connected(oid, "Material")
        used_mats = len(model_mats)
        lem = geo.child("LayerElementMaterial")
        if lem is not None and model_mats:
            mapping = lem.child("MappingInformationType")
            mnode = lem.child("Materials")
            if mapping and mapping.props and str(mapping.props[0]) == "AllSame":
                used_mats = 1
            elif mnode and mnode.props:
                used_mats = len(set(int(x) for x in mnode.props[0])) or 1
        mesh.materials = used_mats
        mesh.has_textures = any(m in textured_materials for m in model_mats)
        # skin
        influences = [0] * len(points)
        for skin_id in connected(geoms[0], "Deformer"):
            for cluster_id in connected(skin_id, "Deformer"):
                cl = objects[cluster_id]
                ind = cl.child("Indexes")
                wts = cl.child("Weights")
                if not ind or not ind.props:
                    continue
                mesh.skinned = True
                weights = list(wts.props[0]) if wts and wts.props else [1.0] * len(ind.props[0])
                bone_ids = connected(cluster_id, "Model")
                root_bone = any(b in root_limbs for b in bone_ids) and len(limbs) > 1
                for vi, w in zip(ind.props[0], weights):
                    if w > 1e-4 and 0 <= int(vi) < len(influences):
                        influences[int(vi)] += 1
                        if root_bone:
                            mesh.root_influences = True
        mesh.max_influences = max(influences, default=0)
        m = world(oid)
        gp = props70(objects[oid])
        geo_m = matmul(translate(gp.get("GeometricTranslation", [0, 0, 0])[:3]),
                       matmul(euler(gp.get("GeometricRotation", [0, 0, 0])[:3]),
                              scale_m(gp.get("GeometricScaling", [1, 1, 1])[:3])))
        m = matmul(m, geo_m)
        world_points = [apply(m, p) for p in points]
        mesh.open_edges = open_edge_count(world_points, polygons)
        box = extent(world_points)
        mesh.size = size_of(box)
        if box:
            boxes.append(box)
        # root scale hint: the largest uniform scale on the chain above the mesh
        sx = math.sqrt(m[0][0] ** 2 + m[1][0] ** 2 + m[2][0] ** 2)
        if abs(math.log10(max(sx, 1e-9))) > abs(math.log10(max(model.root_scale, 1e-9))):
            model.root_scale = sx
        model.meshes.append(mesh)
    model.size = size_of(merge_boxes(boxes))
    return model


def transpose3(m: Mat) -> Mat:
    out = identity()
    for i in range(3):
        for j in range(3):
            out[i][j] = m[j][i]
    return out


PARSE_ERRORS = (struct.error, IndexError, KeyError, ValueError, TypeError, AttributeError, OverflowError,
                ZeroDivisionError, zlib.error, RecursionError, MemoryError, UnicodeError)


def load(path: str) -> Model:
    ext = os.path.splitext(path)[1].lower()
    if not os.path.isfile(path):
        raise ModelError("file not found")
    readers = {".obj": read_obj, ".gltf": read_gltf, ".glb": read_gltf, ".fbx": read_fbx}
    reader = readers.get(ext)
    if reader is None:
        raise ModelError(f"unsupported extension {ext or '(none)'}: use .fbx, .gltf, .glb or .obj")
    try:
        return reader(path)
    except PARSE_ERRORS as err:
        # A damaged or hand-edited file must produce a verdict, not a Python traceback.
        # CLUAU_MODEL_DEBUG=1 re-raises so the reader itself can be fixed.
        if os.environ.get("CLUAU_MODEL_DEBUG"):
            raise
        raise ModelError(f"damaged or unsupported {ext[1:].upper()} file ({type(err).__name__}: {str(err)[:120]}) — "
                         "re-export it from the DCC tool") from err


# --------------------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------------------
def recommended_texture(size_studs: float) -> int:
    """Creator Docs texel guidance: 5 studs -> 256, 10 -> 512, 20 -> 1024."""
    if size_studs <= 5.5:
        return 256
    if size_studs <= 11:
        return 512
    return 1024


def budget_for(kind: str, genre: str | None) -> dict[str, Any]:
    base = dict(KINDS[kind])
    if genre and kind not in ("accessory", "layered", "character"):
        base["tris"] = int(round(base["tris"] * GENRES[genre]["scale"] / 50.0) * 50)
    return base


def check(model: Model, kind: str = "prop", genre: str | None = None) -> list[Finding]:
    out: list[Finding] = []
    add = out.append
    budget = budget_for(kind, genre)
    total = sum(m.triangles for m in model.meshes)
    cage_names = {m.name for m in model.meshes if m.name.endswith(("_InnerCage", "_OuterCage"))}
    render_meshes = [m for m in model.meshes if m.name not in cage_names]

    if not model.meshes:
        add(Finding("MC000", "error", "no meshes found in the file",
                    "Export with Limit to Selected Objects off, or select the mesh objects before exporting."))
        return out

    for m in model.meshes:
        if m.triangles > LIMITS["mesh_triangles"]:
            add(Finding("MC001", "error",
                        f"{m.triangles:,} triangles; Roblox rejects meshes over {LIMITS['mesh_triangles']:,}",
                        "Decimate or retopologize, or split into several meshes.", m.name))
        if m.uv_sets > LIMITS["uv_sets"]:
            add(Finding("MC005", "error", f"{m.uv_sets} UV sets; Studio uses one UV set per mesh",
                        "Delete the extra UV maps (keep the one your textures use).", m.name))
        if m.max_influences > LIMITS["max_influences"]:
            add(Finding("MC004", "error",
                        f"a vertex has {m.max_influences} bone influences; the limit is {LIMITS['max_influences']}",
                        "Blender: Weights > Limit Total (limit 4), then Normalize All.", m.name))
        if m.name in cage_names:
            continue
        if m.materials > 1:
            add(Finding("MC010", "warn", f"{m.materials} materials on one mesh; a MeshPart has one material",
                        "Bake to one texture set, or split by material (each becomes its own MeshPart and draw call).",
                        m.name))
        if m.ngons:
            add(Finding("MC011", "warn", f"{m.ngons} n-gons (faces with more than 4 sides)",
                        "Triangulate or re-cut them as quads so shading is predictable after import.", m.name))
        if m.open_edges:
            add(Finding("MC012", "warn", f"not watertight: {m.open_edges} open edges",
                        "Close holes (Blender: Select > Non-Manifold, then F / Grid Fill). Cards and cages are exempt.",
                        m.name))
        dims = sorted(m.size)
        if dims[2] > 0 and dims[0] <= dims[2] * 1e-4:
            add(Finding("MC013", "warn", "zero thickness on one axis (a flat plane)",
                        "Give it volume (Solidify) or set MeshPart.DoubleSided for foliage cards.", m.name))
        if m.uv_min and m.uv_max and (m.uv_min[0] < -1e-3 or m.uv_min[1] < -1e-3
                                      or m.uv_max[0] > 1.001 or m.uv_max[1] > 1.001):
            add(Finding("MC014", "warn",
                        f"UVs outside 0..1 (u {m.uv_min[0]:.2f}..{m.uv_max[0]:.2f}, v {m.uv_min[1]:.2f}..{m.uv_max[1]:.2f})",
                        "Pack UV islands into 0..1; tiling belongs in a MaterialVariant, not the UVs.", m.name))
        if m.has_textures and m.uv_sets == 0:
            add(Finding("MC021", "warn", "textured but has no UVs", "Unwrap the mesh (U > Smart UV Project).", m.name))
        if m.root_influences:
            add(Finding("MC015", "warn", "the root bone has skin weights",
                        "Move those weights to a child bone; Roblox wants no influences on the root.", m.name))
        if m.triangles > budget["tris"] and m.triangles <= LIMITS["mesh_triangles"] and kind not in ("accessory", "layered"):
            add(Finding("MC030", "warn",
                        f"{m.triangles:,} triangles is over the {kind} budget of {budget['tris']:,}"
                        + (f" for {genre}" if genre else ""),
                        "Decimate, remove hidden faces, bake detail into a normal map.", m.name))

    if model.animations > LIMITS["animations"]:
        add(Finding("MC006", "error", f"{model.animations} animations in one file; Studio imports one per file",
                    "Export each animation separately (Blender: one action per export, NLA tracks off)."))
    leaf = [b for b in model.bones if b.endswith("_end")]
    if leaf:
        add(Finding("MC016", "warn", f"{len(leaf)} Blender leaf bones ({', '.join(leaf[:3])}...)",
                    "Re-export with Armature > Add Leaf Bones off."))
    scaled = [b for b, s in model.bone_scales.items() if any(abs(float(x) - 1.0) > 1e-3 for x in s)]
    if scaled:
        add(Finding("MC017", "warn", f"{len(scaled)} bones are not at scale 1 ({', '.join(scaled[:3])})",
                    "Apply scale on the armature (Ctrl+A > All Transforms) before skinning."))

    # size and scale
    biggest = max(model.size) if model.size else 0.0
    if biggest > LIMITS["part_size_max"]:
        add(Finding("MC018", "error",
                    f"model is {biggest:,.0f} studs across; a MeshPart axis can't exceed {LIMITS['part_size_max']:.0f}",
                    "Usually a 100x scale error: Blender FBX needs Apply Scalings = FBX Unit Scale; files from "
                    "Maya/Max: set the Importer's File Geometry > Scale Unit to the unit the file was modeled in."))
    elif model.fmt.startswith("FBX") and abs(model.root_scale - 100) < 1:
        add(Finding("MC018", "warn", "objects carry a 100x scale: this imports 100 times too big",
                    "Blender FBX export: Transform > Apply Scalings = FBX Unit Scale (all other scales 1.0)."))
    elif model.fmt.startswith("FBX") and abs(model.root_scale - 0.01) < 1e-4:
        add(Finding("MC018", "warn", "objects carry a 0.01 scale: fine for Studio, tiny when re-imported in Blender",
                    "Prefer Apply Scalings = FBX Unit Scale with scene scale 1.0."))
    if 0 < biggest < 0.05:
        add(Finding("MC018", "warn", f"model is only {biggest:.3f} studs across (physics treats < 0.05 as 0.05)",
                    "Check the export scale; a 1.8 m human should be about 5-6 studs tall."))

    # textures
    for t in model.textures:
        label = t.name or t.path or "texture"
        if t.missing:
            add(Finding("MC019", "warn", f"texture {label} is not embedded and not found next to the file",
                        "Blender FBX: Path Mode = Copy + Embed Textures; glTF: use .glb."))
            continue
        if t.fmt and t.fmt not in SUPPORTED_IMAGES:
            add(Finding("MC020", "warn", f"texture {label} is {t.fmt.upper()}; Studio takes PNG, JPG, TGA or BMP",
                        "Convert the image to PNG before importing."))
        side = max(t.width or 0, t.height or 0)
        if side > LIMITS["texture_px"]:
            add(Finding("MC007", "error", f"texture {label} is {t.width}x{t.height}; the maximum is 4096",
                        "Resize to 1024 (props) or 2048 (heroes) at most."))
        elif kind in ("accessory", "layered", "character") and side > LIMITS["marketplace_texture_px"]:
            add(Finding("MC007", "error", f"texture {label} is {t.width}x{t.height}; avatar items allow 2048 at most",
                        "Resize to 1024 or less."))
        elif side:
            rec = max(recommended_texture(biggest), budget["texture"]) if kind in ("hero", "kit") else min(
                recommended_texture(biggest), budget["texture"]) if kind != "character" else budget["texture"]
            if side > rec * 2 or (kind in ("accessory",) and t.channel != "color" and side > 256):
                add(Finding("MC031", "warn",
                            f"texture {label} is {t.width}x{t.height}; about {rec}x{rec} is enough for this asset",
                            "Roblox downsamples under memory pressure anyway: ship the size you need."))

    # kind-specific
    if kind in ("accessory", "layered"):
        acc_total = sum(m.triangles for m in render_meshes)
        if acc_total > LIMITS["accessory_triangles"]:
            add(Finding("MC002", "error",
                        f"{acc_total:,} triangles; accessories are limited to {LIMITS['accessory_triangles']:,}",
                        "Decimate the accessory to 4k triangles or fewer."))
    if kind == "layered":
        for m in render_meshes:
            for suffix in ("_InnerCage", "_OuterCage"):
                if m.name + suffix not in cage_names:
                    add(Finding("MC008", "error", f"missing {m.name}{suffix}",
                                "Layered clothing needs both cages, named after the mesh.", m.name))
    for c in sorted(cage_names):
        base = c.rsplit("_", 1)[0]
        if base not in {m.name for m in render_meshes}:
            add(Finding("MC008", "warn", f"cage {c} has no mesh named {base}",
                        "Cages must be named after their mesh: Shirt, Shirt_InnerCage, Shirt_OuterCage."))
    if kind == "character":
        by_name = {m.name.removesuffix("_Geo"): m.triangles for m in render_meshes}
        for group, (cap, parts) in BODY_GROUPS.items():
            tris = sum(by_name.get(p, 0) for p in parts)
            if tris > cap:
                add(Finding("MC003", "error", f"{group} has {tris:,} triangles; the body limit is {cap:,}",
                            "Reduce that body part (Marketplace limits; custom NPCs should stay close)."))
        if total > BODY_TOTAL:
            add(Finding("MC003", "error", f"body has {total:,} triangles; the limit is {BODY_TOTAL:,}",
                        "Decimate the limbs first: faces and hands read best with the triangles."))
    elif len(render_meshes) > budget["meshes"] and kind in ("prop", "kit", "foliage", "accessory"):
        add(Finding("MC032", "warn",
                    f"{len(render_meshes)} meshes for one {kind}: each MeshPart is at least one draw call",
                    "Join static parts that share a material; keep kit pieces as single meshes."))
    if total > LIMITS["mesh_triangles"] and len(model.meshes) > 1 and kind not in ("character",):
        add(Finding("MC033", "info", f"{total:,} triangles in total across {len(model.meshes)} meshes",
                    "Fine for import (the limit is per mesh), but check the scene budget."))
    out.sort(key=lambda f: (SEVERITY_ORDER[f.severity], f.code, f.mesh))
    return out


# --------------------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------------------
def fmt_size(s: tuple[float, float, float]) -> str:
    return " x ".join(f"{v:.2f}".rstrip("0").rstrip(".") if v < 100 else f"{v:,.0f}" for v in s)


def verdict(findings: list[Finding], strict: bool = False) -> str:
    if any(f.severity == "error" for f in findings):
        return "FAIL"
    if any(f.severity == "warn" for f in findings):
        return "FAIL" if strict else "WARN"
    return "PASS"


def report_text(model: Model, findings: list[Finding], kind: str, genre: str | None, strict: bool) -> str:
    lines = []
    total = sum(m.triangles for m in model.meshes)
    lines.append(f"{model.path}  [{model.fmt}{' · ' + model.generator if model.generator else ''}]")
    lines.append(f"  checked as: {kind}" + (f" for {genre}" if genre else "")
                 + f" · budget {budget_for(kind, genre)['tris']:,} tris/mesh")
    lines.append(f"  meshes {len(model.meshes)} · triangles {total:,} · vertices {sum(m.vertices for m in model.meshes):,}"
                 f" · textures {len(model.textures)} · bones {len(model.bones)} · animations {model.animations}")
    lines.append(f"  size {fmt_size(model.size)} studs (up axis {model.up_axis}; {model.unit_note})")
    if model.meshes:
        name_w = min(max(len(m.name) for m in model.meshes), 28)
        lines.append(f"  {'mesh':<{name_w}}  {'tris':>7}  {'verts':>7}  uv  mat  ngon  open  size")
        for m in model.meshes:
            lines.append(f"  {m.name[:name_w]:<{name_w}}  {m.triangles:>7,}  {m.vertices:>7,}  {m.uv_sets:>2}  "
                         f"{m.materials:>3}  {m.ngons:>4}  {m.open_edges:>4}  {fmt_size(m.size)}")
    for t in model.textures:
        dims = f"{t.width}x{t.height}" if t.width else "?"
        where = "embedded" if t.embedded else ("missing" if t.missing else "file")
        lines.append(f"  texture {t.name} ({t.channel}) {dims} {t.fmt or '?'} {where}")
    for note in model.notes:
        lines.append(f"  note: {note}")
    icons = {"error": "x", "warn": "!", "info": "i"}
    for f in findings:
        where = f" [{f.mesh}]" if f.mesh else ""
        lines.append(f"  {icons[f.severity]} {f.code}{where} {f.message}")
        if f.fix:
            lines.append(f"      fix: {f.fix}")
    lines.append(f"  verdict: {verdict(findings, strict)}")
    return "\n".join(lines)


def report_json(model: Model, findings: list[Finding], kind: str, genre: str | None, strict: bool) -> dict[str, Any]:
    return {
        "file": model.path,
        "format": model.fmt,
        "generator": model.generator,
        "kind": kind,
        "genre": genre,
        "triangles": sum(m.triangles for m in model.meshes),
        "size_studs": [round(v, 4) for v in model.size],
        "up_axis": model.up_axis,
        "bones": len(model.bones),
        "animations": model.animations,
        "meshes": [{
            "name": m.name, "triangles": m.triangles, "vertices": m.vertices, "faces": m.faces, "ngons": m.ngons,
            "uv_sets": m.uv_sets, "materials": m.materials, "open_edges": m.open_edges,
            "max_influences": m.max_influences, "size_studs": [round(v, 4) for v in m.size],
        } for m in model.meshes],
        "textures": [{
            "name": t.name, "channel": t.channel, "width": t.width, "height": t.height, "format": t.fmt,
            "embedded": t.embedded, "missing": t.missing,
        } for t in model.textures],
        "findings": [{"code": f.code, "severity": f.severity, "mesh": f.mesh, "message": f.message, "fix": f.fix}
                     for f in findings],
        "verdict": verdict(findings, strict),
    }


def budgets_markdown() -> str:
    rows = ["| Kind | Triangles per mesh | Meshes | Texture | Use for |", "|---|---|---|---|---|"]
    for name, k in KINDS.items():
        rows.append(f"| `{name}` | {k['tris']:,} | {k['meshes']} | {k['texture']} | {k['what']} |")
    rows.append("")
    rows.append("| Genre | Kind budget × | Visible triangles | Draw calls | Why |")
    rows.append("|---|---|---|---|---|")
    for name, g in GENRES.items():
        rows.append(f"| `{name}` | {g['scale']:g} | {g['scene_tris']:,} | {g['draw_calls']} | {g['why']} |")
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Check .fbx/.gltf/.glb/.obj files against Roblox limits and budgets.")
    ap.add_argument("files", nargs="*")
    ap.add_argument("--kind", choices=sorted(KINDS), default="prop")
    ap.add_argument("--genre", choices=sorted(GENRES))
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--strict", action="store_true", help="warnings fail too")
    ap.add_argument("--print-budgets", action="store_true", help="print the budget tables as Markdown")
    args = ap.parse_args(argv)
    if args.print_budgets:
        print(budgets_markdown())
        return 0
    if not args.files:
        ap.error("give at least one model file")
    status = 0
    results = []
    for path in args.files:
        model: Model | None = None
        problem = ""
        try:
            model = load(path)
        except KeyError as exc:
            problem = f"malformed file: missing {exc}"
        except (ModelError, OSError, struct.error, zlib.error, ValueError, IndexError) as exc:
            problem = str(exc)
        if model is None:
            msg = f"{path}: cannot read: {problem}"
            if args.json:
                results.append({"file": path, "error": problem, "verdict": "ERROR"})
            else:
                print(msg, file=sys.stderr)
            status = 2
            continue
        findings = check(model, args.kind, args.genre)
        v = verdict(findings, args.strict)
        if v == "FAIL" and status == 0:
            status = 1
        if args.json:
            results.append(report_json(model, findings, args.kind, args.genre, args.strict))
        else:
            print(report_text(model, findings, args.kind, args.genre, args.strict))
            print()
    if args.json:
        print(json.dumps(results if len(results) != 1 else results[0], indent=2))
    return status


if __name__ == "__main__":
    sys.exit(main())
