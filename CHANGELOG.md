# Changelog

All notable changes to **cluau** are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.8.0] - 2026-12-28

Bug-hunt release: the UI kit, the 3D-model tools and the thinnest guides were audited line by line, fuzzed,
type-checked and run for real (luau-lsp strict analysis, a 1,500-file model fuzzer, Blender 5.3.1 through bpy).

### Fixed
- **Model checker hangs and crashes on damaged files:** a truncated ASCII FBX (unclosed quote) looped forever; a
  corrupted binary FBX array length allocated gigabytes and was killed for lack of memory; a node offset pointing
  backwards looped; out-of-range face indices and NaN positions raised raw Python errors. Every damaged file now
  gets a clear `ModelError` verdict (`CLUAU_MODEL_DEBUG=1` re-raises for debugging). 10 regression tests, each one
  confirmed failing on 1.7.0.
- glTF: percent-encoded URIs (`my%20mesh.bin`) were reported "not found"; damaged accessor counts and truncated
  GLBs are reported instead of crashing.
- `Components.formatNumber`: 999,999 printed "1000K" and 99,960 "100.0K"; NaN/inf reached the screen. Now
  `Shared/Format` (pure, Lune-tested): "1.0M", "100K", "—", "∞"; plus `Format.clock` and `Format.percent`.
- Modals: clicking empty panel space could fall through to the click-to-close scrim (backstop added); the modal
  bound Escape, which belongs to the Roblox menu; on landscape phones the shop shrank tap targets to ~27 px — UI now
  never scales below `Theme.TouchMinScale` on touch, fits the screen width and scrolls its body.
- Buttons: `setText` during loading overwrote the loading text; disabling a held button left it pressed; long
  labels in fixed-width buttons overflowed (now truncated). Panel headers with a subtitle overflowed their row.
- Input: Components guessed the device from `LastInputType`/`TouchEnabled`; now `UserInputService.PreferredInput`.
  UIController never switched InputController to the Menu context (gameplay actions fired behind the shop) and
  sprint could stay on when a menu opened; both wired (`Components.ModalStackChanged`, `InputController.MenuChanged`).
  `autoScale` stopped following the viewport after `CurrentCamera` was replaced.
- Theme contrast: rarity names were drawn in raw rarity hues (meadow Legendary 2.17:1). Presets now generate
  `Theme.RarityText` (same hue, ≥ 4.6:1); the validator checks muted text at 4.5:1, hover/pressed accents,
  sunken surfaces and outline buttons; `hush` hover accent fixed (4.48 → 4.57). Font list now matches the engine
  reference (`GothamSSm` removed, `BuilderExtended` added).
- Style tiles: one bad font weight made Google Fonts reject the whole stylesheet; rarity labels used unreadable hues.
- Strict type check of all 33 templates (new solver, real place layout) went from 23 diagnostics to 0, fixing real nits on the way:
  `TradeService` reconciliation now validates the partner id from saved data; `xpcall` error capture works under
  the new solver; typed sort comparators; `ThemePresets` exports a `Preset` type.
- `blender_export.py`: a trailing `--out`/`--kind` crashed; unknown kinds are rejected; a damaged export no longer
  ends in a traceback. Verified end to end on Blender 5.3.1 (FBX and GLB).
- VFX guide said to toggle `Highlight.Enabled` instead of destroying — but disabled Highlights still use one of the
  client's 255 slots. Corrected.

### Added
- `tools/typecheck.py` + CI job: luau-lsp strict analysis of every template with a generated place sourcemap.
- Lint CL028 (info): input guessing via `TouchEnabled`/`LastInputTypeChanged`/`GetLastInputType`; CL029 (warn):
  deprecated `AudioPlayer.AssetId`.
- Guides: 2D games on the 3D engine (`PlaneConstraint`, docs of 2026-12-08), driver ownership + speed check,
  physics units and debugging; pathfinding limits (3,000 studs, 20,000 nodes), `CheckOcclusionAsync`, perception;
  post-processing and a pooled client effects module; AudioPlayer regions/`IsReady`/`AudioAnalyzer` and feel rules;
  experience notifications (13+, one per day), invites, referrals and events for retention.
- Workflows: every playbook now ends with a "Done when" gate and concrete checks.
- 3 evals (39 total).

## [1.7.0] - 2026-12-27

Developer-news release: every change in Roblox/creator-docs from 2026-12-12 to 2026-12-26 (`f1ece7c..c8bbcdb`,
168 files) was read and folded into the skill, along with the December DevForum announcements.

### Added
- **`templates/server/PresenceGate.luau`**: pre-roll video ads (rolling out from 2026-12-15) mean
  `PlayerAdded` fires long before a mobile player can play. `OnConnected`, `WhenReady` (Connected + character),
  `ConnectedPlayers` and opt-in `UseManualSpawning` gate gameplay on `Player.Presence`.
- Lint **CL120** (client "I loaded" remote via `game.Loaded`/`IsLoaded`), **CL121** (rounds, timers, tutorials
  or spawn ForceFields started on `PlayerAdded` with no Presence check), **CL122** (`DeserializeValue` without
  `pcall`) and **CL027** (`CreateAssetAsync`/`CreateAssetVersionAsync` → `CreatePlatformContentAsync`), with
  fixtures `unsafe_join.luau`, `unsafe_serialize.luau` and a `bad.luau` line.
- sharp-edges CX-74–CX-78: join before load, unsafe deserialization, the new Hz60 simulation default, the paid
  random items FAQ, ad rewards for under-13 players.
- References: `SerializationService:SerializeValue`/`DeserializeValue` for saving datatypes (limits, failure
  cases); paid random items FAQ (shop refreshes, paid chains, rounding, pity, zero-benefit outcomes, no random
  ad rewards); 13+ ad-reward rules and the 4-question check; pre-roll ads; `Workspace.ReplicationFrequency` /
  `ReplicationThroughput`; scheduled experience notifications; `CreatePlatformContentAsync` (structured errors,
  MCP `asset:write`); account verification levels for trading; `Atmosphere.StartDistance`; audio viewport
  visualizations and Audio Activity Monitor; Character Controller `Configuration` + `UIState`; SLIM supported and
  excluded models and grouping advice; Team Test sessions; experiment segments; `VirtualInput` touch; Headless
  Studio and voxel buffers as Early Access only; Open Cloud hash maps.
- 3 evals (pre-roll round start, paid shop refresh, Mongolian CFrame save).

### Changed
- `RoundService` only counts players whose `Player.Presence` is `Connected` (a player still watching a pre-roll
  ad was pulled into rounds and counted toward the minimum).
- `TradeService` requires `Player:IsVerified(Enum.VerifiedLevel.Low)` (configurable, skipped in Studio) and tells
  unverified players where to verify.
- FTUE and analytics guidance: start onboarding and log step 1 once the player is Connected.
- Launch workflow: join-flow test with Show Preroll Ad; paid-random-item and ad-reward compliance.
- Regenerated `platform-features.md` and `deprecated-index.md` from the new docs; every reference re-stamped.

### Fixed
- `server-authority.md` said `BindToSimulation` defaults to Hz30; the engine reference now documents Hz60.

## [1.6.0] - 2026-12-14

3D-model release: the skill now checks real model files, knows the exact numbers, and gives a Blender
recipe that was verified by exporting with Blender 5.3.1 and measuring the result.

### Added
- **`scripts/model_check.py`** (standard library only): reads FBX 7.x binary (32- and 64-bit headers, zlib
  arrays) and ASCII, glTF, GLB and OBJ; reports per mesh triangles, vertices, UV sets, materials, n-gons, open
  edges, bone influences and size in studs; measures embedded or adjacent textures from their headers. Hard
  Roblox limits are errors (20k triangles, 4 influences, 1 UV set, 1 animation, 4096/2048 textures, 2048-stud
  parts, 4k accessories, R15 body groups, cages); studio budgets by `--kind` × `--genre` are warnings.
  `--json`, `--strict`, `--print-budgets`. Validated on Blender exports and ~50 assimp sample files.
- **`scripts/blender_export.py`**: runs inside Blender 4.2+ (tested on 5.3): preflight (units, transforms,
  triangles after modifiers, n-gons, UV maps, materials, weights, root weights, cages, actions), export with the
  documented FBX/glTF settings, then `model_check.py`. Never saves the `.blend`.
- **`references/model-specs.md`**: hard limits with sources, kind × genre budgets (generated from the tool and
  tested to match), texture sizing, a measured scale table (Blender's default FBX imports 100× too big),
  Blender and Maya recipes, Studio import settings, collision/render fidelity/instancing/SLIM, symptom → fix.
- **`workflows/asset-import.md`**: brief → block out → preflight/export → check → import → set up → verify → report.
- `assets-pipeline.md` §6b: `ProceduralModel` generators (with a compiled example) and custom terrain
  materials (`Terrain:SetMaterialSlot`, slots 23–63, `SolidMaterialIndex`).
- `tests/test_model_check.py` (26 tests): Blender fixtures plus byte-level FBX 7.4/7.5/7.7, ASCII FBX, OBJ,
  glTF and GLB writers; the budget table in the reference is tested against the tool.
- 3 evals (Blender scale, model budgets, Mongolian model check).

### Changed
- `assets-pipeline.md`: texture-size contradiction resolved (import 4096, Marketplace 2048, PBR guidance 1024),
  R15 body triangle limits, the 2027-02-18 Avatar Joint Upgrade and *Constraint Type = Joint Upgrade* on import.
- SKILL.md router, performance rules, reference map, tools list and model response format point at the new
  tools and reference.

## [1.5.0] - 2026-12-14

Freshness + studio-practice release: resynced with Roblox's 2026-12-12 docs, caught the deprecations and
platform changes that landed since 1.4, and fixed real bugs found by auditing the templates again.

### Added
- **Datatype alias deprecations (docs 2026-12):** lint CL024 (`:lerp`, `Vector3.min/max`) and CL025
  (`.magnitude`, `.unit`, `cf.p`, `.Position.x`, `.Color.r`, `Vector3.new(…).y`), context-aware so user tables
  (`item.unit`, `point.x`) and library calls (`vector.magnitude`, `math.lerp`) are never flagged.
  `migrate_legacy.py` M24–M31 rewrite them automatically (`:lerp` stays manual).
- **Avatar Joint Upgrade (all R15 games from 2027-02-18):** lint CL026 for `Motor6D` lookups and
  `Neck.C0`-style writes on character joints; migration guidance (Transform in PreSimulation, IKControl,
  `CharacterBreakJointsOnDeath`) in SKILL.md §3, deprecated-apis.md, sharp-edges CX-69.
- **`PlayerTextService` + `TextRules`** (Lune-tested): every player-written text others see — sanitize
  (UTF-8, invisible/bidi characters, length in characters), server-enforced 1 submission / player / 60 s per
  surface (Roblox otherwise limits all text in the game), filter, persist raw + refilter on join, stale-result
  guard. Lint CL119 flags filtering without a rate limit.
- **`TelemetryService` + `TelemetryLogic`** (Lune-tested): AnalyticsService wrapper for onboarding/recurring
  funnels, economy sources/sinks, progression and custom events — static-name checks, cardinality budgets
  matching the documented limits, per-server share of 120 + 20 × CCU/min, Studio printing, pcall everywhere.
  `ShopService` logs purchases as economy sinks.
- **`references/analytics-telemetry.md`** — what the platform already provides (Error Report, Observability),
  documented limits, what to instrument per question and genre, release-day workflow.
- **`Trove:AttachToCharacter(player, character)`** — cleans on respawn and on leave.
- `LeaderboardService.NextResetAt()` for reset countdowns.
- 4 new evals (datatype aliases, pet names, ragdolls, onboarding analytics); sharp-edges CX-69…CX-73;
  monetization note on `GetProductInfoAsync` no longer returning `ProductId` for passes (2027-01-21).
- `tests/luau`: 117 tests (TextRules, TelemetryLogic added).

### Changed
- Deprecation data resynced: 616 deprecated members (was ~560); `platform-features.md` regenerated
  (16 features, incl. Avatar Joint Upgrade and the text-surface rules). All references re-verified (493 API
  references, 0 missing).
- CL077 now matches the real beta syntax (`export local|const|function`, `if/while local|const`); `const`
  alone is shipped and stays valid.
- Text filtering examples follow the official sample (no context argument for non-chat text).
- Launch workflow: telemetry plan, text/joint compliance sweep, Error Report "new errors since" after publish.

### Fixed
- **`tools/sync_deprecations.py` silently stopped updating `platform-features.md`** after Roblox renamed the feed
  (`latest-features.json` → `best-practices/best-practices.json`); it now finds either and fails loudly.
- The resync would have flagged `item.name`, `order.number` and `cfg.unit` everywhere (new datatype aliases
  `BrickColor.name`, `.number`, `Ray.unit`) — excluded from generic rules; regression lines in good.luau.
- `RoundService`: players teleported onto the map fell into the void when a round aborted or crashed; after
  results it respawned every player in the server (now only those still on the map).
- `MovementService` leaked a connection and the old character on every respawn when
  `PlayerCharacterDestroyBehavior` is off (it relied on old characters being destroyed).
- `LeaderboardService` weekly board reset on Thursday 00:00 UTC (Unix epoch weekday); now Monday, configurable.
- `audit_project.py` printed expressions as string literals and truncated call arguments in the persistence map.

## [1.4.0] - 2026-11-23

Designer-quality UI: Cluau now works the way a UI designer does (mood → style tile → preset → wireframe →
states), so screens stop looking like the same AI template with a different hue.

### Added
- **7 theme presets** (`skills/cluau/assets/themes/*.json`): lantern, meadow, candy, orbit, grimoire, hush, arena.
  Each is a whole *shape language* — button style (chunky / raised / flat / outline / text), shadow (hard / soft /
  none), gloss, radii, stroke weights, two font families + a numbers face, and a motion personality (spring
  frequency/damping) — matched to genres, not just a palette.
- **`tools/build_themes.py`** — validates presets (WCAG contrast for Text/Surface, TextMuted, TextOnBackground,
  OnAccent, OnDanger; real Roblox font families only; ≤ 3 families) and generates
  `templates/ui/ThemePresets.luau`; `--check` runs in CI and `tools/build.py check`.
- **`scripts/style_tile.py`** — renders presets (or a custom theme JSON) to an HTML style tile: palette with
  contrast ratios, type specimen, buttons in every state, currency pill, progress, toast, rarity cards, and a
  16:9 HUD/shop mock. Judge the look before writing a Frame.
- **`templates/shared/Spring.luau`** — damped spring (fixed substeps, Lune-tested) used by Components for press,
  hover and sink motion; Reduced Motion snaps.
- **`references/ui-screen-recipes.md`** — 10 layouts designers reuse (HUD per genre, shop, inventory, item detail,
  daily rewards, quest tracker, settings, results, trade, loading) with states and mistakes.
- **ui-design-system.md §1b "How designers actually work"** and designer techniques (60-30-10, value before hue,
  depth system, gloss rules, neutral disabled, nested radii, numbers face, real copy).
- **Lint:** CL097 raw `Color3` in UI code (use role tokens), CL098 more than 3 font families in one file.
- **Tests:** `tests/test_themes.py` (contrast math, preset validity, distinct presets, generated file in sync,
  style tile renders) and `tests/luau/Compile.spec.luau` (every template parses and compiles with Luau).

### Changed
- `Theme.luau` reads the chosen preset (`local PRESET = "lantern"`) and supports `COLOR_OVERRIDES` to make a
  preset your own; exposes `Shape`, `Spring`, `Font.Numbers`, `TextOnBackground`, personality-scaled motion.
- `Components.button` is built as root → depth shadow + face, so chunky buttons sink into a hard shadow,
  raised buttons lift on a soft one, flat/outline use caps; gloss is a gradient; disabled is neutral and matte.
  New `fill` prop, `face` handle and `Components.buttonHeight`.
- `Components.panel` returns `{instance, face, body, closeButton}` with theme depth; close button is a real
  themed button with a drawn X.
- `UIController` shop cards derive their height from tokens (no overflow on deep-shadow themes); coin counter
  uses the numbers face.
- `scaffold.py` places `ThemePresets.luau` and `Spring.luau`.

### Fixed
- Modal panel could sit under its own click-to-close scrim (same Sibling ZIndex) — panel now ZIndex 2.
- Toast fade-out could hang a thread forever when the toast was evicted mid-fade.

## [1.3.0] - 2026-11-23

Competitive gap release: what the best Roblox skills (roblox-suite, ro-engineer) and Anthropic's skill
practices have that Cluau lacked — rebuilt around Cluau's strengths (tests, verified APIs, Mongolian, UI).

### Added
- **Router + 10 workflows** (`skills/cluau/workflows/`): new-game, implement-feature, debug-error,
  migrate-legacy, security-audit, performance-audit, economy-audit, retention-audit, ui-screen, launch —
  phases, tools per phase, explicit outputs. SKILL.md opens with an intent router.
- **Three tools no other Roblox skill ships:**
  - `scripts/migrate_legacy.py` — safe codemods for legacy Luau (23 rewrites; strings/comments untouched;
    idempotent; leaves judgement calls as MANUAL items).
  - `scripts/audit_project.py` — remote-handler inventory (validated / rate-limited / yields), client/server
    placement errors, DataStore map, ProcessReceipt/BindToClose, lint summary. Found two real gaps in Cluau's own
    templates (unthrottled catalog RemoteFunction, implicit trade-version validation) — fixed.
  - `scripts/economy_sim.py` — exact event-based progression simulation with SLOW_START / GRIND_WALL / SPIKE /
    TRIVIAL / UNREACHABLE flags and rebirths.
- **Specialist references** (verified against creator-docs): `studio-mcp.md` (official tool map, verify loop,
  safety rules, Open Cloud via MCP), `open-cloud.md` (keys, 60-day auto-expiry, CI place publishing, rate-limit
  headers, support tooling vs session locks), `npc-ai.md`, `physics-vehicles.md`, `vfx.md`,
  `audio-animation.md`, `retention-design.md` (ethical hooks, red lines).
- **Templates:** `Restock` (deterministic cross-server shop rotations, Lune-tested), `LiveOpsService`
  (ConfigService + restock + server-wide events), `NpcService` (one-loop patrol/chase/return AI), `AudioController`
  (Audio API mixer), and design docs (`templates/docs/`: game design doc, system design, plan).
- **Paired evals:** `run_evals.py compare <baseline> <skill>`; 7 new cases (26 total).

### Fixed (independent review of this release's new templates)
- **LiveOpsService:** per-player stock limits lived in server memory and reset on rejoin/server hop → now in the
  session-locked profile (`StockPurchases`); `ReleaseStock` added; guidance not to gate ProcessReceipt on stock;
  events are only announced after the MemoryStore flag is stored (a failed write used to self-cancel the event
  everywhere); out-of-order messages can't replace a newer event.
- **NpcService:** a tagged template outside workspace (e.g. ServerStorage) made `SetNetworkOwner` throw and
  stopped every NPC → workspace-only registration, `CanSetNetworkOwnership` guard, per-instance `pcall`, re-register
  on ancestry change; stale path results (from an old mode/goal) are dropped via request ids.
- **AudioController:** crossfades now fade the track, not the bus — saved volumes can't be overwritten and rapid
  track changes can't ratchet music toward silence; previous fades are cancelled.
- `sharp-edges.md`: CX-66 (in-memory per-player limits), CX-67 (stale async results), CX-68 (startup loops).

### Changed
- `tools/build.py` also verifies `workflows/` links. Lune suite: 57 specs.

## [1.2.0] - 2026-11-22

Self-verification release: the skill now tests, lints and reviews its own output.

### Added
- **Luau unit tests (Lune)** — `tests/luau/` specs for `RateLimiter`, `Guard`, `BufferCodec`, `Trove` and
  `TradeLogic` (51 tests: truncated buffers, NaN, oversized length prefixes, stale trade versions, self-trades,
  all-or-nothing swaps…). Mutation-checked: removing a guard makes the suite fail. CI job installs Lune.
- **Independent review mode** — `agents/cluau-reviewer.md` (Claude Code plugin agent) and
  `references/review-workflow.md` (verbatim reviewer prompt, when review is mandatory, checklists).
  SKILL.md now requires a fresh reviewer for remotes/data/purchases/trades/rounds/teleports.
- `sharp-edges.md` grew from 35 to 65 ID'd bugs (trade dupes, bait-and-switch, respawn races, streaming nil,
  teleport-data trust, leaderboard write spam…) plus fast-review heuristics.
- **High-risk system templates** — `TradeLogic` + `TradeService` (dupe-proof trading), `RoundService`
  (Phase/EndsAt replication, death/leave/respawn), `LeaderboardService` (MemoryStore live board + slow
  OrderedDataStore), `InputController` (Input Action System contexts and bindings).
- **Security lint rules** — CL110 `SetAsync` on player keys, CL111 non-idempotent `ProcessReceipt`, CL112
  `PurchaseGranted` without persistence, CL113 prompt/click/touch handlers without distance checks, CL114
  unvalidated remote handlers, CL115 client sending prices/damage, CL116 `PlayerAdded` without `GetPlayers`,
  CL117 DataStore without `BindToClose`, CL118 ScreenGui without `ResetOnSpawn` decision; file-level rule
  engine; unsafe/safe security fixtures.
- **Bilingual eval suite** — `evals/cases.json` (19 Mongolian/English cases incl. no-trigger cases) and
  `tools/run_evals.py` (grades responses, lints every Luau code block, checks Mongolian replies; `run --cmd
  "claude -p"` generates responses). Grader has its own tests.
- "Last verified" stamps on every hand-written reference, enforced by `tools/build.py check`.

### Fixed (found by running the new independent reviewer on this release's own templates)
- **TradeService:** crash between the two players' saves could dupe/lose items → two-phase trade journal
  (`TradeJournal_v1`) + `AppliedTrades` markers + load-time reconciliation that applies a missing side only
  when the partner's saved data proves the trade committed. Per-player trade cooldown.
- **DataService:** save coalescing (one queued save per profile; trade/receipt spam can't drain the DataStore
  budget); lock heartbeat for idle profiles (a stale lock could let another server discard the last save);
  `AddLoadStep` and `ReadSavedAsync` hooks; `AppliedTrades` field.
- **RoundService:** `RequestStreamAroundAsync` before teleporting (players fell through unstreamed maps);
  abort with no rewards if fewer than `MIN_PLAYERS` actually start (solo reward farming); elimination also
  when the Humanoid disappears or the character changes; round connections cleaned on error; participation
  paid from the starting roster.
- **LeaderboardService:** separate live/all-time pending tallies (a partial failure double-counted scores),
  entries removed only after successful writes, in-flight guard against concurrent flushes, players already
  in-game get the board, round winners wired in.
- **InputController / new MovementService:** client no longer sets WalkSpeed (escaped server slows, false
  anti-cheat flags); sprint is a server intent. Backspace no longer closes menus while typing.
- **BufferCodec:** `writer(0)` looped forever; truncation could split UTF-8 characters.
- **ModerationService:** ban wave iterates a snapshot.
- `server-authority.md`: `PlayerScriptsUseInputActionSystem` is a Workspace property.
- `RateLimiter` rejects NaN/negative costs and accepts an injectable clock.
- `tools/verify_api_refs.py` now also checks `StarterPlayer.*` references.

## [1.1.0] - 2026-11-22

Deep-research release: rebuilt against Roblox's official docs (`Roblox/creator-docs` @ 2026-11-21) and
big-studio practice, with ideas adapted from excaldev/ro-engineer (MIT).

### Added
- **Official-docs sync** — `tools/sync_deprecations.py` turns Roblox's docs source into
  `scripts/data/deprecated_apis.json`, `references/deprecated-index.md` (~560 deprecated members) and
  `references/platform-features.md` (Roblox's agent-facing "use this now" feed, CC BY 4.0).
- **Hallucination check** — `tools/verify_api_refs.py` verifies every `Class:Member` / `Enum.X.Y` in the skill
  exists in the official docs (CI job + weekly docs-drift workflow).
- Linter rules **CL200–CL203** generated from the docs (391 deprecated names, only names deprecated on every
  class), plus CL053 (legacy Chat is gone, now an error), CL059 (PhysicsService), CL064 (`Chatted`), CL077
  (unshipped Luau syntax), CL078 (`PromptProductPurchaseFinished`).
- New references: `genre-playbooks.md` (14 genres incl. farming/idle, steal, fishing, dress-up, survival;
  ownership maps, exploits, budgets), `server-authority.md`, `assets-pipeline.md` (Blender/FBX/glTF,
  20k-tri meshes, PBR, instancing, SLIM, collision, rigs, lighting, AI assets, free-model vetting,
  asset-compliance gate), `polish-qa-launch.md` (game feel, Audio API, accessibility, device lab,
  Experiments, discovery signals, launch checklist), `sharp-edges.md` (35 ID'd bugs), `toolchain-workflow.md`
  (evidence levels, Rojo, CI, Studio MCP verification).
- Templates: `BufferCodec.luau` (bounds-checked untrusted buffer reader), `ModerationService.luau`
  (evidence + delayed `BanAsync` waves). UI components honour `ReducedMotionEnabled` and
  `PreferredTransparency`.
- `tests/fixtures/good.luau` must-not-flag fixture.

### Changed
- SKILL.md thinks like a studio: genre classification, scale-to-risk, ownership maps, no yields between
  check and mutate, hard performance budgets, evidence honesty (report exactly what was checked).
- Corrected now-deprecated advice: PhysicsService → `workspace` (WorldRoot) collision groups; reserved
  servers via `TeleportOptions.ReservedServerId` + GUID; `…Async` renames; `GroupService:GetRolesInGroupAsync`;
  Roblox Plus instead of Premium; Input Action System; `CoreUISafeInsets` for HUD; July 2026 DataStore budgets
  and storage; ProcessReceipt audits and external developer-product sales; age-based accounts.
- Rojo pin 7.7.1; Lune added.

### Fixed
- Linter false positives: `math.pow`, `unpack` and `table.maxn` are valid Luau.

## [1.0.0] - 2026-11-22

### Added
- `skills/cluau/SKILL.md` — the core Cluau prompt: operating loop with a mandatory
  self-review gate, modern strict Luau rules, deprecated → modern API table,
  client/server architecture, exploit-proof remote handling, anti-slop UI doctrine,
  session-locked data, ethical monetization, performance, response format.
- Reference library (`skills/cluau/references/`): `luau-modern`, `deprecated-apis`,
  `architecture`, `networking-security`, `data-persistence`, `ui-design-system`,
  `performance`, `monetization-policy`, `game-design`, `debugging-testing`,
  `mongolian-glossary`.
- Production templates (`skills/cluau/templates/`): server/client bootstraps, `Net`
  remote registry, `Guard` validators, `RateLimiter`, `Trove`, `Config`,
  session-locked `DataService`, idempotent `MonetizationService`, validated
  `ShopService`, design-token `Theme`, stateful `Components` (button, panel, modal,
  toast, auto-scale, input detection) and a sample `UIController` HUD + shop.
- `scripts/luau_lint.py` — zero-dependency linter with 49 rules for deprecated APIs,
  unsafe patterns and UI-slop markers; line/file suppressions; JSON output.
- `scripts/scaffold.py` — generates a Rojo project (Selene, StyLua, Rokit, `.luaurc`)
  from the templates.
- Claude Code plugin + marketplace manifests (`.claude-plugin/`).
- `tools/build.py` validation and packaging; CI and tag-driven GitHub Release workflows.
- Bilingual (Mongolian / English) README, example prompts, contributing guide.

[Unreleased]: https://github.com/d3vnmd/cluau/compare/v1.8.0...HEAD
[1.8.0]: https://github.com/d3vnmd/cluau/releases/tag/v1.8.0
[1.7.0]: https://github.com/d3vnmd/cluau/releases/tag/v1.7.0
[1.6.0]: https://github.com/d3vnmd/cluau/releases/tag/v1.6.0
[1.5.0]: https://github.com/d3vnmd/cluau/releases/tag/v1.5.0
[1.4.0]: https://github.com/d3vnmd/cluau/releases/tag/v1.4.0
[1.3.0]: https://github.com/d3vnmd/cluau/releases/tag/v1.3.0
[1.2.0]: https://github.com/d3vnmd/cluau/releases/tag/v1.2.0
[1.1.0]: https://github.com/d3vnmd/cluau/releases/tag/v1.1.0
[1.0.0]: https://github.com/d3vnmd/cluau/releases/tag/v1.0.0
