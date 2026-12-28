# Workflow: migrate legacy code

Use for old scripts, free-model code, tutorials from before 2023, or Output warnings about deprecated APIs.

1. **Back up / commit first.** Then dry run: `python3 scripts/migrate_legacy.py <src>` → review the diff
   (`wait` → `task.wait`, `:connect` → `:Connect`, `game.X` → `GetService`, `SetPrimaryPartCFrame` → `PivotTo`,
   pre-2025 names → `…Async`, lowercase datatype aliases, …).
2. **Apply:** `--write`. Strings and comments are never touched; re-run the dry run to confirm nothing is left.
3. **Manual list:** every `MANUAL` line needs judgement (deprecated-apis.md, deprecated-index.md):
   - BodyMovers → constraints (`LinearVelocity`, `AlignPosition`, `AlignOrientation`; physics-vehicles.md).
   - `FindPartOnRay` / Region3 → `workspace:Raycast` / `GetPartBoundsInBox` with params.
   - `PhysicsService` collision-group calls → the `workspace` collision-group API.
   - Legacy teleports → `TeleportAsync` + reserved servers; legacy chat → TextChatService.
   - `SetAsync` player data → session-locked `UpdateAsync` (DataService template).
   - `Humanoid:LoadAnimation` → the `Animator`; `Motor6D` C0/C1 on R15 → Avatar Joint Upgrade (CL026).
   - Input guessing (`TouchEnabled`, `LastInputTypeChanged`) → `UserInputService.PreferredInput` (CL028).
4. **Security pass on free-model code:** `require(<number>)`, `getfenv`, `loadstring`, obfuscated strings,
   unexpected `HttpService` (networking-security.md §8). Remove before anything else.
5. **Architecture smells** after syntax is modern: 40 loose Scripts → bootstrap + services; client-trusted
   remotes → validators; `_G` state → modules. Do these only if the user wants a refactor; otherwise list them.
6. **Verify:** `scripts/luau_lint.py` (0 errors), `scripts/audit_project.py`, a Server & Clients playtest of the
   touched features.

**Done when:** the dry run reports no remaining automatic changes, every MANUAL line is fixed or listed with a
reason, and lint shows no deprecated-API errors.
