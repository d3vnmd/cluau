# Workflow: 3D model → Studio (make, check, import, ship)

Use when the user makes, exports, imports or reviews a 3D model, or asks "why does my model look wrong in
Studio". Numbers and settings live in `references/model-specs.md`; art direction, PBR and store vetting in
`references/assets-pipeline.md`.

1. **Brief the asset** (model-specs.md §2): what it is (`prop`, `kit`, `hero`, `character`, `accessory`,
   `layered`, `foliage`), which genre, how many copies will be on screen, and the closest gameplay camera
   distance. Write the budget down: *"Crate, prop, simulator: ≤ 1,500 triangles, one 256² texture set,
   used about 200 times."*
2. **Block out at stud scale** (model-specs.md §4–5): Blender Unit System = None, 1 unit = 1 stud, origin at the
   real pivot, checked against an R15 avatar for scale. Silhouette first; bake detail into normals.
3. **Preflight and export.** If the user has Blender, run
   `blender -b <file>.blend --python scripts/blender_export.py -- --out <name>.fbx --kind <kind>` (or have them run
   it from the Text Editor). Fix every `x` it prints; it refuses to export while errors remain. Without the
   script, follow the §5 export checklist by hand.
4. **Check the file:** `python3 scripts/model_check.py <file> --kind <kind> --genre <genre>`. Errors are Roblox
   limits (the import fails or the asset breaks); warnings are studio budgets and hygiene: fix them or say why
   they stay (foliage cards are open and flat on purpose). For a folder of exports, use `--strict --json` and
   summarise per file.
5. **Import** with the §7 settings (Upload off while iterating, World Forward Front / Up Top, Scale Unit Stud,
   Merge Meshes off for kits, Constraint Type Joint Upgrade for characters). Save an Import Preset per kind.
6. **Set it up in Studio** (model-specs.md §8): Anchored for static props; CollisionFidelity by role (Box,
   Hull, Default; Precise only when needed; non-gameplay decoration with CanCollide, CanTouch and CanQuery
   off); RenderFidelity Automatic; SurfaceAppearance or MaterialVariant per art direction; duplicate kit pieces
   instead of re-importing them; Package anything reused; `LevelOfDetail = SLIM` on static models under about 64
   studs once streaming is on.
7. **Verify in place:** Shift+F2 render stats and Scene Analysis with the asset at its real count, on a
   phone-sized viewport, ideally on a low-end Android device. Compare against the genre's visible triangles and
   draw calls (§2).
8. **Report:** per asset the kind, triangles against budget, texture sizes, the `model_check.py` verdict and what
   was measured in Studio. Never say an asset "will pass moderation" or "runs fine on mobile" unless that was
   checked.
