# VFX — Particles, Beams, Trails That Read Well and Run on Phones

> Last verified: 2026-12-28 against Roblox/creator-docs (ParticleEmitter, Beam, Trail, Highlight, Light,
> post-processing effects, GlobalWind).

## Contents
1. Principles
2. ParticleEmitter essentials
3. Flipbooks
4. Beams, trails, highlights, light
5. Replication: who emits?
6. Performance budget
7. Recipes
8. Lighting & post-processing
9. Client effect module (pooled, culled, Reduced Motion aware)
10. Checklist

---

## 1. Principles

- VFX communicate: a hit, a pickup, danger, rarity. If an effect doesn't explain something, cut it.
- Match the art direction (stylized games: chunky shapes and solid colors; realistic: soft alpha, subtle light).
- Anticipation → impact → dissipation: a short build-up, a strong 1–3 frame peak, a fading tail.
- Always gate camera shake and flashing on the player's Reduced Motion setting (`GuiService.ReducedMotionEnabled`).

## 2. ParticleEmitter essentials

| Property | Use |
|---|---|
| `Rate` / `:Emit(count)` | continuous vs burst. For impacts: `Enabled = false` and call `Emit(n)` |
| `Lifetime` (NumberRange) | keep short (0.2–1.5 s) for gameplay feedback |
| `Speed`, `SpreadAngle`, `Acceleration`, `Drag` | motion and gravity feel |
| `Size`, `Transparency` (NumberSequence) | grow/shrink and fade over life — fade out instead of popping |
| `Color` (ColorSequence) | use the game's palette tokens |
| `LightEmission` (0–1) | additive glow for magic/fire; 0 for smoke/dust |
| `LightInfluence` | 0 = unaffected by scene lighting (UI-like pop), 1 = lit like the world |
| `Brightness` | HDR-style intensity for glowy effects |
| `Squash`, `Rotation`/`RotSpeed`, `Orientation` | motion stretch and facing |
| `ZOffset` | draw order relative to other effects |
| `Shape`, `ShapeStyle`, `ShapeInOut`, `ShapePartial` | emit from volume/surface of box/sphere/cylinder/disc |
| `TimeScale` | slow-motion / hit-stop on effects |
| `LockedToPart`, `VelocityInheritance` | effects that follow a moving source |

## 3. Flipbooks

Animated textures over a particle's life: `FlipbookLayout` (2×2, 4×4, 8×8, or `Custom` with `FlipbookSizeX`/`FlipbookSizeY`), `FlipbookMode` (Loop/OneShot/PingPong/Random), `FlipbookFramerate`, `FlipbookStartRandom`, `FlipbookBlendFrames` (linear crossfade between frames instead of an instant swap — smoother smoke at low frame counts). The docs' example: a 1024×1024 sheet in an 8×8 layout = 64 frames. One flipbook sheet replaces several emitters — cheaper and more readable (explosions, smoke puffs, sparks). `OneShot` plays the sheet once over each particle's lifetime, so match `Lifetime` to the animation.

Wind: with `Drag > 0` and `WindAffectsDrag = true`, particles follow `Workspace.GlobalWind` — the same vector that moves terrain grass and dynamic clouds, so smoke, leaves and snow agree with the environment for free.

## 4. Beams, trails, highlights, light

- `Beam` between two Attachments: lasers, tethers, auras; `TextureSpeed` for flow, `Segments` + `CurveSize0`/`CurveSize1` for arcs, `Width0`/`Width1` for taper, `FaceCamera` so a flat beam never disappears edge-on.
- `Trail` on a moving Attachment pair: weapon swings, dashes, cosmetics (great monetizable cosmetic). `Lifetime` sets how long segments live; `MinLength` stops new segments while the attachments barely move (no flicker when standing still); `MaxLength` (studs, 0 = unlimited) caps a dash streak; `WidthScale` tapers it; `FaceCamera` for ribbons.
- Texture modes (Beam and Trail): `Stretch` repeats the texture `TextureLength` times over the whole length and stretches with it; `Wrap` tiles every `TextureLength` studs and stays put relative to the attachments; `Static` "stamps" the texture where it was rolled out (footprints, tire marks).
- `Highlight`: outline/fill for interactables and targets. The client shows at most **255** Highlights at once; extra ones are silently ignored, and a **disabled Highlight still takes a slot**. Toggle `Enabled` for things that flicker on and off (hover, aim), but **destroy** a Highlight you won't show again. One Highlight on a Model covers all its parts. `DepthMode`: `AlwaysOnTop` for objectives seen through walls (teammates, quest target), `Occluded` for "this is interactable" outlines.
- `PointLight`/`SpotLight`/`SurfaceLight` flashes for impacts — very short, few at a time; `Shadows` only on lights that need them (shadow-casting lights cost more, worst on phones).

## 5. Replication: who emits?

- Cosmetic effects run on **clients**. The server sends one event ("HitAt", position, kind) or sets an attribute; each client spawns the effect locally. This saves bandwidth and server CPU and lets clients skip distant effects.
- The client that caused the action can play its effect immediately (prediction) and ignore the server echo for itself.
- Never let clients decide gameplay through effects (a client-fired "explosion" remote must not deal damage).

## 6. Performance budget

- Every ParticleEmitter is its own draw call; many overlapping transparent particles = overdraw (worst on phones).
- Pool emitters for frequent effects (one emitter per effect type, `Emit(n)` at a moved attachment) instead of cloning parts.
- Cull by distance on the client (skip effects > ~150 studs away, reduce `Emit` counts at medium range).
- Keep textures small (64–256 px) and shared across effects.
- Destroy transient emitters after `Lifetime.Max` (or reuse them). A pooled emitter that should stop right now: `Enabled = false` then `:Clear()` removes the particles already alive.
- Beams and Trails are cheap per instance but transparent: dozens of overlapping trails in a lobby are overdraw too — cap cosmetic trails per player and hide them beyond ~100 studs.

## 7. Recipes (starting values)

| Effect | Recipe |
|---|---|
| Coin pickup | burst `Emit(8)`, Lifetime 0.3–0.5, Speed 6–10, Size 0.4→0, LightEmission 0.6, gold palette + UI number pop |
| Melee hit | burst `Emit(12)` sparks (Squash 1, Lifetime 0.15–0.3) + 2-frame flash light + hit-stop 0.05 s |
| Level up | ring burst (Shape Disc, outward), Beam column 1 s, music sting, UI banner |
| Danger zone | slow `Rate` 4–8 smoke, LightInfluence 1, red-tinted, ground decal pulse |
| Rarity aura (Legendary) | low-rate sparkles (Rate 3–6) with rarity color; never on every common item |

## 8. Lighting & post-processing

Post-processing effects live in `Lighting` (or the Camera for per-player looks) and apply to the whole screen —
they set the mood more cheaply than many local effects:

| Effect | Use | Watch out |
|---|---|---|
| `BloomEffect` | glow on bright surfaces/neon/emissive particles | high `Intensity` washes out UI-like particles; tune with `LightEmission` |
| `BlurEffect` | menus over gameplay, damage | never as a permanent filter; tween `Size`, reset on close |
| `ColorCorrectionEffect` | brightness/contrast/saturation/tint for mood, hit flash, low-health desaturate | animate briefly; respect Reduced Motion for flashes |
| `DepthOfFieldEffect` | cinematics, photo mode | in gameplay it hides information |
| `SunRaysEffect` | outdoor mood | costs on low-end devices; subtle values |
| `ColorGradingEffect` | `TonemapperPreset` Default (vivid, post-2019) or Retro (pre-2019 look; docs: keep lights ≤ 1.0 brightness for the full retro look) | pick once per art direction |

`Atmosphere` (density, haze, glare) and the skybox set distance and time-of-day mood; change them on the client
for zone transitions (tween over 1–2 s). Damage/heal flashes: tween a `ColorCorrectionEffect` for ≤ 0.2 s and
skip it entirely when `GuiService.ReducedMotionEnabled` is on.

## 9. Client effect module (pooled, culled, Reduced Motion aware)

The server only says *what happened where*; each client decides whether and how much to show.

```luau
--!strict
-- StarterPlayerScripts/Controllers/EffectsController (ModuleScript)
local GuiService = game:GetService("GuiService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local EffectsController = {}

local FAR_STUDS = 150
local templates = ReplicatedStorage:WaitForChild("Effects") -- Attachments holding pre-tuned emitters
local anchor = Instance.new("Part") -- one invisible anchored carrier part for every pooled attachment
anchor.Name = "EffectAnchor"
anchor.Anchored = true
anchor.CanCollide = false
anchor.CanQuery = false
anchor.CanTouch = false
anchor.Transparency = 1
anchor.Size = Vector3.one
anchor.Parent = Workspace

local pool: { [string]: Attachment } = {}

local function carrier(kind: string): Attachment?
	local existing = pool[kind]
	if existing then
		return existing
	end
	local template = templates:FindFirstChild(kind)
	if not (template and template:IsA("Attachment")) then
		warn(`[Effects] no effect template named {kind}`)
		return nil
	end
	local made = template:Clone()
	for _, emitter in made:GetDescendants() do
		if emitter:IsA("ParticleEmitter") then
			emitter.Enabled = false -- burst-only: Emit() drives it
		end
	end
	made.Parent = anchor
	pool[kind] = made
	return made
end

--- Plays a burst effect at a world position. Distance-culled and scaled down at medium range.
function EffectsController.Burst(kind: string, position: Vector3, count: number)
	local camera = Workspace.CurrentCamera
	if not camera then
		return
	end
	local distance = (camera.CFrame.Position - position).Magnitude
	if distance > FAR_STUDS then
		return
	end
	local attachment = carrier(kind)
	if not attachment then
		return
	end
	attachment.WorldPosition = position
	local scale = if distance > FAR_STUDS * 0.5 then 0.5 else 1
	if GuiService.ReducedMotionEnabled then
		scale *= 0.5
	end
	for _, emitter in attachment:GetDescendants() do
		if emitter:IsA("ParticleEmitter") then
			emitter:Emit(math.max(1, math.round(count * scale)))
		end
	end
end

return EffectsController
```

Moving one attachment and calling `Emit` is safe for overlapping bursts: particles already emitted stay where
they were born (unless `LockedToPart` is on). Use one carrier per effect kind; give effects that must follow a
moving target (auras, trails) their own attachment on that target instead.

## 10. Checklist

- [ ] Every effect explains a game event; the strongest effects are reserved for the rarest events.
- [ ] Spawned on clients from one server event; the server never waits on or trusts an effect.
- [ ] Pooled (`Emit` on a reused emitter), distance-culled, counts reduced at range and on Reduced Motion.
- [ ] No flashing faster than ~3 times per second; shakes and flashes off under Reduced Motion.
- [ ] Highlights: < 255 alive including disabled ones; destroyed when done.
- [ ] Shadows only on lights that need them; textures ≤ 256 px and shared.
- [ ] Tested on a phone in the busiest scene (lobby with 20+ players' cosmetics).
