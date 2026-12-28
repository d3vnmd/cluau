# Model Specs, Budgets & the Blender → Studio Recipe

> Last verified: 2026-12-27 against Roblox/creator-docs @ c8bbcdb (docs snapshot 2026-12-26). Scale and export
> behaviour was checked by exporting with Blender 5.3.1 and measuring the files with `scripts/model_check.py`.

Use this file when the user is making, exporting, importing or reviewing a 3D model. `assets-pipeline.md` covers
art direction, PBR, lighting, store vetting and AI assets. This file has the numbers and the exact steps.

## Contents
1. Hard limits (Roblox rejects or breaks the asset)
2. Budgets by asset kind and genre (studio guidance)
3. Texture sizes
4. Scale, units and axes: why models import 100× too big
5. Blender recipe (FBX and glTF)
6. Maya and other tools
7. Studio import settings
8. After import: collision, render fidelity, instancing, SLIM
9. `model_check.py` and `blender_export.py`
10. Symptom → cause → fix

---

## 1. Hard limits

| What | Limit | Source page |
|---|---|---|
| Triangles per mesh | **20,000** | art/modeling/specifications |
| Rigid or layered accessory | **4,000** triangles | avatar/rigid-accessories, layered-accessories specifications |
| R15 body (Marketplace) | Head 4,000 · Torso 1,750 · each arm or leg 1,248 · **total 10,742** | avatar/character-bodies/specifications |
| Bone influences | **4 per vertex**; none on the root bone; bones at scale 1 | art/modeling/specifications |
| UV sets | **1** per mesh, coordinates inside 0–1 (overlaps allowed) | texture-specifications |
| Materials | **1** per mesh object | texture-specifications |
| Animation | **1** track per exported file | art/modeling/specifications |
| Texture size | up to **4096×4096**; Marketplace avatar items **2048** max | texture-specifications, avatar specifications |
| Texture formats | `.png` `.jpg` `.tga` `.bmp` | texture-specifications |
| Normal maps | **OpenGL** tangent space (green up), RGB | texture-specifications |
| Part size | 0.001 to **2048** studs per axis; below 0.05 physics treats it as 0.05 | `BasePart.Size` |
| Geometry | watertight, no zero-thickness faces, quads where possible, no n-gons | art/modeling/specifications |
| Cages | named `<Mesh>_InnerCage` / `<Mesh>_OuterCage`; never delete cage vertices or edit cage UVs | art/modeling/specifications |
| Runtime `EditableMesh` | 60,000 vertices, 20,000 triangles | `EditableMesh` |

Import formats: `.fbx`, `.gltf`/`.glb`, `.obj`. FBX and glTF carry hierarchy, PBR textures, cages, rigs,
skinning, animation and vertex colors; OBJ is geometry and materials only.

## 2. Budgets by asset kind and genre

These are **studio guidance for a mobile-first game**, not Roblox limits. They keep a scene inside the
comfortable range in `performance.md` §8: about 100–300 draw calls and 150k–400k visible triangles on a low-end
phone. `model_check.py --kind <kind> --genre <genre>` applies them. The genre factor scales the kind's
triangle budget (accessory, layered and character budgets are platform limits, so they never scale).

<!-- budgets:start -->
| Kind | Triangles per mesh | Meshes | Texture | Use for |
|---|---|---|---|---|
| `prop` | 2,000 | 4 | 512 | Props players see up close: crates, furniture, pickups |
| `kit` | 1,000 | 1 | 1024 | Modular environment pieces (walls, floors, trims) on a shared trim sheet |
| `hero` | 10,000 | 8 | 1024 | Hero props, weapons, vehicles, bosses: the things players look at |
| `character` | 10,742 | 15 | 1024 | R15 bodies and custom NPC/StarterCharacter rigs |
| `accessory` | 4,000 | 1 | 256 | Rigid accessories (hats, pets worn on the body) |
| `layered` | 4,000 | 3 | 512 | Layered clothing (mesh + _InnerCage + _OuterCage) |
| `foliage` | 800 | 2 | 512 | Trees, bushes, grass clumps (repeated hundreds of times) |

| Genre | Kind budget × | Visible triangles | Draw calls | Why |
|---|---|---|---|---|
| `obby` | 0.75 | 150,000 | 150 | many platforms on screen, phones, fast camera |
| `simulator` | 0.75 | 200,000 | 200 | crowded servers, pets and effects multiply every asset |
| `tycoon` | 0.75 | 200,000 | 200 | every plot repeats the same buildings |
| `social` | 1 | 250,000 | 200 | avatars dominate; keep the world light |
| `shooter` | 1 | 300,000 | 250 | weapons are seen up close; maps must stay readable |
| `horror` | 1.25 | 300,000 | 250 | tight indoor views and slow movement allow more detail |
| `rpg` | 1 | 400,000 | 300 | big worlds: StreamingEnabled + SLIM carry the distance |
| `racing` | 1 | 300,000 | 250 | vehicles are heroes; trackside props must be cheap |
<!-- budgets:end -->

How a studio spends a budget:
- **Count what repeats.** A 2,000-triangle crate used 300 times costs 600k triangles. A bush placed 2,000 times
  should be 300–800 triangles, or a SLIM model, or terrain decoration.
- **Spend on silhouettes.** Triangles go where the outline curves at gameplay distance. Bake panel lines,
  bolts and seams into the normal map.
- **One mesh, one material, one draw call.** A kit piece is one mesh on a shared trim sheet, so 200 walls
  instance into a few draw calls. Merge static clusters that share a material; keep anything that moves,
  breaks or recolors as its own MeshPart.
- **Measure in place.** Shift+F2 render stats and Scene Analysis (`performance.md`) on a real low-end Android
  phone, not the editor on a desktop GPU.

## 3. Texture sizes

Creator Docs texel guidance (also used by `model_check.py`): about **256² for a 5-stud object, 512² for 10
studs, 1024² for 20 studs**. Parts show 1024² over an 8×8-stud face and terrain 512² over 8×8 studs, so match
those densities and nothing looks blurry next to the built-in materials.

| Map | Format | Notes |
|---|---|---|
| Color (albedo) | RGB 24-bit | no lighting or shadows baked in |
| Normal | RGB 24-bit, **OpenGL** | Substance/Blender default; flip green if the source is DirectX |
| Roughness / Metalness / Emissive mask | 8-bit grayscale | one channel each |

- Rigid accessories: non-albedo maps ≤ 256². PBR maps above 1024² are rarely worth their memory.
- Roblox downsamples textures under memory pressure, so oversized textures waste download and memory first,
  then get shrunk anyway. Ship the size you need.
- Prefer trim sheets and `MaterialVariant`s for buildings and terrain; unique textures for heroes only.

## 4. Scale, units and axes

**Studio reads the numbers in the file as studs** (Importer *Scale Unit* defaults to Stud) and applies the
node transforms. Blender's default FBX export writes geometry in Blender units but puts a **100× scale** on
every object (FBX works in centimetres), so a 2 m cube imports **200 studs** wide. Measured on Blender 5.3.1:

| Blender export setting | UnitScaleFactor | Object scale | Imports as |
|---|---|---|---|
| Defaults (Apply Scalings = All Local) | 1 | 100 | **200 studs** ✗ |
| **Apply Scalings = FBX Unit Scale** (recommended) | 100 | 1 | 2 studs ✓ |
| Transform › Scale = 0.01 | 1 | 1 | 2 studs ✓, but tiny when re-imported into Blender |
| Scene Unit Scale = 0.01 | 1 | 1 | 2 studs ✓, but modifiers and the camera get awkward |
| glTF / OBJ, any setting above | n/a | 1 | 2 studs ✓ |

- Model with **1 Blender unit = 1 stud** (Scene › Units › Unit System = None). R15 bodies must be **4–8 studs
  tall** (Marketplace bounding box), so a door is roughly 7–9 studs. Block out against an avatar in Studio
  before modelling a whole kit.
- Blender is **Z-up**; Studio is **Y-up**. The exporter converts (Up = Y); never rotate the model by hand to
  compensate.
- Files from Maya or Max are usually modeled in centimetres. Either export at the right scale, or set the
  Importer's **File Geometry › Scale Unit** to the unit the file was modeled in.
- `model_check.py` prints the size in studs as Studio's default import would make it, and flags a 100× scale
  (MC018).

## 5. Blender recipe

**Once per file**
1. Scene Properties › Units: **Unit System = None**, Rotation = Degrees, Unit Scale = 1.0.
2. Model at stud scale. Put the origin where the pivot belongs (bottom centre for props that sit on the
   ground, the hinge for doors, the grip for tools): Object › Set Origin.
3. Name objects the way they should appear in Explorer (`Door_Frame`, not `Cube.017`). Names with `_Att`
   become Attachments; `_InnerCage`/`_OuterCage` become cages.

**Before every export**
4. Apply transforms: select › Ctrl+A › **All Transforms** (rotation and scale 1; negative scale flips normals).
5. One material per mesh. Several materials on one object become several draw calls; bake them into one
   texture set, or split the object on purpose.
6. One UV map, unwrapped inside 0–1. Delete extra UV maps (lightmap UVs do nothing in Roblox).
7. Clean geometry: Mesh › Clean Up › Merge by Distance; Select › Select All by Trait › Non-Manifold to find
   holes; Face › Triangulate or re-cut n-gons; Mesh › Normals › Recalculate Outside.
8. Rigs: Weight Paint › Weights › **Limit Total = 4**, then **Normalize All**; no weights on the root bone;
   apply the armature's scale before skinning.
9. Animation: one action per file. Mute the NLA tracks you are not exporting.

**Export FBX** (File › Export › FBX)
- Include: **Limit to Selected Objects** on.
- Transform: **Apply Scalings = FBX Unit Scale**, Scale 1.0, **Forward = Z Forward, Up = Y Up**.
- Path Mode = **Copy** and press the **Embed Textures** button next to it.
- Armature: **Add Leaf Bones off**.
- Bake Animation: **off**, unless this file carries the one animation (or FACS data).

**Export glTF** (File › Export › glTF 2.0): choose **glTF Binary (.glb)** so textures travel inside the file,
Include › Limit to Selected Objects, Transform › **+Y Up** on, Data › Mesh › Apply Modifiers on.
glTF needs no scale fix and is the least error-prone path for static props.

`blender_export.py` does steps 4–9 as checks (it reports, it doesn't change your scene) and exports with
exactly these settings.

## 6. Maya and other tools

- **Maya**: File › Export All › FBX export. Geometry: Smooth Mesh and Referenced Asset Content on. Animation
  off unless needed (then Bake Animation). Embed Media on. Advanced › Units: Automatic; Axis Conversion › Up
  Axis = **Y**. Freeze transformations first; joints at scale 1, rotation 0.
- **3ds Max / others**: export FBX 2014 (7.4) or newer, Y-up, centimetres, then set the Importer's Scale Unit
  to Centimeter.
- `model_check.py` reads FBX 7.x (binary and ASCII). Re-export FBX 6.x files.

## 7. Studio import settings (File › Import 3D)

| Setting | Use | Why |
|---|---|---|
| Upload to Roblox | **off while iterating**, on for the final import | avoids inventory clutter |
| Set Pivot to Scene Origin | on (default) for kits | identical pivots let pieces snap |
| Use Imported Pivot (per object) | on (default) | keeps the origin you set in Blender |
| World Forward / World Up | **Front / Top** for Blender files | keeps orientation |
| Scale Unit | **Stud** for files built at stud scale | otherwise the unit the file was made in |
| Insert Using Scene Position | on for kits placed in Blender | pieces land where you put them |
| Anchored | on for static props (off by default) | unanchored props fall and cost physics time |
| Merge Meshes | **off** for kits; on only for one-off static clusters | merging breaks instancing |
| Make Double Sided | off; only foliage cards and thin cloth | renders both sides at extra cost |
| Rig Type | R15 or Custom Humanoid for characters | advanced R15 rigs use Custom Humanoid |
| Constraint Type | **Joint Upgrade** for characters | AnimationConstraint joints (see §8) |

Save these as an Import Preset per asset kind (props, kits, characters) so the whole team imports the same way.

## 8. After import

- **Collision** (`TriangleMeshPart.CollisionFidelity`, set in Studio; scripts can't read or change it at runtime):
  `Box` for small or decorative props; `Hull` for simple convex shapes; `Default` for concave props players
  touch; `PreciseConvexDecomposition` only where precision matters (expensive). Decoration with no gameplay:
  `CanCollide`, `CanTouch` and `CanQuery` all false. Huge complex meshes: invisible Box parts as colliders.
- **Render fidelity**: leave `RenderFidelity = Automatic` (highest under 250 studs, medium 250–500, lowest
  beyond). `Precise` everywhere costs frame time.
- **Instancing**: import a kit piece **once**, then duplicate it in Studio. The same MeshId with the same
  texture or SurfaceAppearance renders as one draw call; re-importing a piece gives it a new ID. Manage kits as
  Packages.
- **SLIM** (beta; needs StreamingEnabled, a published place and Team Create): set `Model.LevelOfDetail = SLIM`
  on **static** models (no Humanoid, nothing changed at runtime, no animation), each under about 64 studs across.
  It replaces `StreamingMesh` and keeps distant scenery visible as one composite mesh.
- **Characters**: from **2027-02-18 every R15 avatar spawns with AnimationConstraint joints** (no opt-out;
  `StarterPlayer.AvatarJointUpgrade`). Code that searches for Motor6Ds or writes `C0`/`C1` breaks. Import custom
  characters with *Constraint Type = Joint Upgrade* so NPCs and player avatars use the same joints and the same
  scripts (`audio-animation.md`). Animate with `Animator`, never by setting joint offsets.
- **Procedural kit pieces** (stairs, fences, shelves) that must resize cleanly: build a `ProceduralModel` with a
  generator module instead of hand-scaling meshes (`assets-pipeline.md` §6b).

## 9. Tools

`scripts/model_check.py` (Python 3.10+, standard library only) reads `.fbx` (binary and ASCII 7.x, including
7.5+ 64-bit files and zlib arrays), `.gltf`, `.glb` and `.obj`:

```bash
python3 scripts/model_check.py Crate.fbx                       # prop budget
python3 scripts/model_check.py Sword.glb --kind hero --genre shooter
python3 scripts/model_check.py exports/*.fbx --kind kit --genre tycoon --strict --json
python3 scripts/model_check.py --print-budgets                 # the tables in §2
```

Per mesh it reports triangles, vertices, UV sets, materials, n-gons, open edges and size in studs; per file the
textures (embedded or next to the file, measured from the image header), bones and animations. Exit code 0 =
pass, 1 = errors (or warnings with `--strict`), 2 = unreadable file.

| Code | Severity | Finding |
|---|---|---|
| MC000 | error | no meshes in the file |
| MC001 | error | mesh over 20,000 triangles |
| MC002 | error | accessory over 4,000 triangles |
| MC003 | error | R15 body part group or total over budget |
| MC004 | error | vertex with more than 4 bone influences |
| MC005 | error | more than one UV set |
| MC006 | error | more than one animation in the file |
| MC007 | error | texture over 4096 (or over 2048 for avatar items) |
| MC008 | error/warn | layered clothing missing a cage, or a cage with no matching mesh |
| MC010 | warn | more than one material on a mesh |
| MC011 | warn | n-gons |
| MC012 | warn | not watertight (open edges, after welding UV seams) |
| MC013 | warn | zero thickness on one axis |
| MC014 | warn | UVs outside 0–1 |
| MC015 | warn | skin weights on the root bone |
| MC016 | warn | Blender leaf bones (`*_end`) |
| MC017 | warn | bones not at scale 1 |
| MC018 | error/warn | over 2048 studs, a 100× or 0.01× object scale, or under 0.05 studs |
| MC019 | warn | texture neither embedded nor next to the file |
| MC020 | warn | texture format Studio won't take (WebP, KTX2, DDS, GIF) |
| MC021 | warn | textured mesh without UVs |
| MC030 | warn | over the kind × genre triangle budget |
| MC031 | warn | texture more than twice the size the object needs |
| MC032 | warn | many meshes for one prop (draw calls) |
| MC033 | info | file total above 20,000 triangles (fine per mesh; check the scene) |

What it can't know: whether the art looks good, whether normals face outward, whether a DirectX normal map
was used, or how the asset reads at gameplay distance. Look at it in Studio on a phone-sized viewport.

`scripts/blender_export.py` runs inside Blender 4.2 LTS or newer (tested with 5.3):

```bash
blender -b Crate.blend --python scripts/blender_export.py -- --out Crate.fbx --kind prop
blender -b Hero.blend  --python scripts/blender_export.py -- --out Hero.glb --selected --kind hero
blender -b Rig.blend   --python scripts/blender_export.py -- --check-only
```

It checks units, applied transforms, triangles after modifiers, n-gons, UV maps, materials, bone weights,
root weights, cages and actions; refuses to export while errors remain; exports with the §5 settings; then runs
`model_check.py` on the result. In the Blender UI, open it in the Text Editor and press Run Script to export the
selection next to the `.blend` file. It never saves or changes the `.blend` file.

## 10. Symptom → cause → fix

| Symptom in Studio | Cause | Fix |
|---|---|---|
| Model is huge (100×) | Blender FBX default Apply Scalings | FBX Unit Scale (§4), or export `.glb` |
| Model is tiny | modeled in metres or centimetres at real-world size | build at stud scale, or set Scale Unit |
| Lying on its side | axes not converted or rotated by hand | Forward Z / Up Y on export; apply rotation |
| Textures missing | textures not embedded | Path Mode = Copy + Embed Textures, or `.glb` |
| Faces invisible from one side | flipped normals or negative scale | Recalculate Outside; apply scale |
| Faceted or odd shading | n-gons, missing smoothing | quads or triangulate; Shade Auto Smooth |
| Mesh rejected on import | over 20,000 triangles | Decimate or split (MC001) |
| Several MeshParts from one object | several materials | one material per mesh (MC010) |
| Rig twists or explodes | more than 4 influences, unapplied armature scale | Limit Total 4, apply scale |
| Extra bones named `_end` | Add Leaf Bones on | turn it off (MC016) |
| Only one animation imported | several actions or NLA tracks | one animation per file (MC006) |
| Walk-through or stuck collisions | Box or Hull on a concave mesh | Default or PreciseConvexDecomposition |
| Kit pieces each cost a draw call | each piece imported separately | import once, duplicate (§8) |
| Distant buildings pop out | streamed out with no LOD | SLIM on static models under ~64 studs |
| `model_check.py`: "damaged or unsupported … file", "truncated", "header says … bytes" | the upload/copy cut the file short, a text-mode transfer mangled a binary FBX, or another tool wrote an invalid file | re-export from the DCC tool and copy it as binary; if it persists, export `.glb` instead |
| `model_check.py`: "NaN/infinite vertex positions" or "a face uses vertex N" | degenerate geometry from a broken modifier, a failed boolean, or a buggy exporter | apply modifiers, Mesh › Clean Up › Merge by Distance / Delete Loose, re-export; Studio rejects these files too |
| glTF texture or buffer "not found" though the file is there | it sits in another folder, or the name was changed after export | keep `.bin`/textures next to the `.gltf` (spaces are fine: URIs are percent-decoded), or export `.glb` |
