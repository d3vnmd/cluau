# Physics & Vehicles — Constraints, Ownership, Stability

> Last verified: 2026-12-28 against Roblox/creator-docs (Workspace physics properties, constraint classes, VehicleSeat,
> physics units, 2D physics guide of 2026-12-08).

## Contents
1. Assemblies, anchoring, sleep
2. Mover constraints (replace BodyMovers)
3. Mechanical constraints
4. Network ownership & Server Authority
5. Stepping and performance
6. Vehicles
7. Common mistakes
8. 2D games on the 3D engine
9. Units & debugging

---

## 1. Assemblies, anchoring, sleep

- An **assembly** is parts rigidly joined (WeldConstraint/Motor6D); it moves as one body. `AssemblyMass`, `AssemblyLinearVelocity`, `AssemblyAngularVelocity`, `AssemblyRootPart`.
- Anchor everything static. Unanchored decoration costs simulation and replication.
- Resting assemblies sleep; waking many at once (explosions) spikes CPU — pool debris and clean it up.
- Mass: `CustomPhysicalProperties = PhysicalProperties.new(density, friction, elasticity, frictionWeight, elasticityWeight)`; `Massless = true` on visual welded parts so they don't change handling.

## 2. Mover constraints (BodyMovers are deprecated)

| Goal | Constraint | Key properties |
|---|---|---|
| Hold a velocity | `LinearVelocity` | `VelocityConstraintMode` (Line/Plane/Vector), `VectorVelocity`, `MaxForce`, `RelativeTo` |
| Push with a force | `VectorForce` | `Force`, `RelativeTo`, `ApplyAtCenterOfMass` |
| Pull toward a point | `LineForce` | magnitude, `ReactionForceEnabled` |
| Reach a position | `AlignPosition` | `Mode` (OneAttachment for world target), `Responsiveness`, `MaxForce`, `MaxVelocity` |
| Reach an orientation | `AlignOrientation` | `Mode`, `Responsiveness`, `MaxTorque`, `PrimaryAxisOnly` |
| Spin | `AngularVelocity` | `AngularVelocity`, `MaxTorque`, `RelativeTo` |
| Torque | `Torque` | `Torque`, `RelativeTo` |

All need an `Attachment` (Attachment0). For one-off impulses use `BasePart:ApplyImpulse(impulse)` / `ApplyAngularImpulse` (on the owner's side).

## 3. Mechanical constraints

| Use | Constraint |
|---|---|
| Doors, wheels, flaps | `HingeConstraint` (`ActuatorType` None/Motor/Servo, `TargetAngle`, `AngularSpeed`, `ServoMaxTorque`, limits) |
| Pistons, elevators | `PrismaticConstraint` / `CylindricalConstraint` |
| Suspension | `SpringConstraint` (`Stiffness`, `Damping`, `FreeLength`) + `CylindricalConstraint` |
| Ropes, chains | `RopeConstraint`, `RodConstraint` |
| Ball joints, ragdolls | `BallSocketConstraint` |
| Characters (2026) | `AnimationConstraint` joints via `StarterPlayer.AvatarJointUpgrade` |

Weld static attachments with `WeldConstraint` (not `Weld` unless you need C0/C1).

## 4. Network ownership & Server Authority

- By default the engine gives ownership of unanchored assemblies near a player to that player — their client simulates it, and **an exploiter can move it anywhere**.
- `part:SetNetworkOwner(nil)` = server simulates (secure, adds input latency); `SetNetworkOwner(player)` for that player's own vehicle (responsive, server must sanity-check speed/position); `SetNetworkOwnershipAuto()` to restore defaults.
- Ownership can't be set on anchored parts; set it on the assembly root.
- Competitive physics games (sports balls, racing, combat movement): use **Server Authority** (`server-authority.md`) instead of hand-tuned ownership.

## 5. Stepping and performance

- `Workspace.PhysicsSteppingMethod`: `Fixed` (stable, highest rate) or `Adaptive` (assigns assemblies to lower rates when safe — often large CPU savings for big worlds). Choose per experience and profile.
- Collision cost: `CollisionFidelity` Box/Hull for small props; `CanCollide/CanTouch/CanQuery = false` on decoration; collision groups (`workspace:RegisterCollisionGroup`, `part.CollisionGroup`) to skip irrelevant pairs.
- Budget ~40–60 moving replicated assemblies per player view; beyond that, move visuals on clients.
- Moving many anchored parts: `workspace:BulkMoveTo` (or animate bone/Motor6D `Transform`).

## 6. Vehicles

Two proven builds:
1. **VehicleSeat + HingeConstraint motors**: read `Throttle`/`Steer` (or `ThrottleFloat`/`SteerFloat`) from the seat on the **owner's** side; drive wheel hinges (`ActuatorType = Motor`, `AngularVelocity`, `MotorMaxTorque`); steer with servo hinges. `MaxSpeed`, `Torque`, `TurnSpeed` on the seat for simple cars.
2. **Raycast/constraint controller**: a chassis with `VectorForce`/`LinearVelocity` + `AlignOrientation`, suspension from raycasts — more control, more code.

Ownership: give the driver network ownership when they sit (`Occupant` changed → owner = driver) for responsive handling, and validate on the server (speed, position deltas) — or use Server Authority. Remove ownership when they leave.

```luau
--!strict
-- Server: driver owns the car while seated; the server owns it otherwise and checks speed.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")

local MAX_SPEED = 120 -- studs/s: a little above the car's real top speed

local function bindVehicle(seat: VehicleSeat)
	local root = seat.AssemblyRootPart
	seat:GetPropertyChangedSignal("Occupant"):Connect(function()
		local humanoid = seat.Occupant -- a Humanoid, not a Player
		local character = if humanoid then humanoid.Parent else nil
		local driver = if character and character:IsA("Model") then Players:GetPlayerFromCharacter(character) else nil
		if root and not root.Anchored then
			root:SetNetworkOwner(driver) -- nil = server
		end
	end)
	local speedCheck = RunService.Heartbeat:Connect(function()
		if root and seat.Occupant and root.AssemblyLinearVelocity.Magnitude > MAX_SPEED then
			-- Physics glitches can spike speed too: clamp first, flag repeated offenders, never auto-ban.
			root.AssemblyLinearVelocity = root.AssemblyLinearVelocity.Unit * MAX_SPEED
		end
	end)
	seat.Destroying:Connect(function()
		speedCheck:Disconnect() -- no per-car connection may outlive the car (CX-13)
	end)
end

-- Tag each car's VehicleSeat "Vehicle" (Tag Editor or CollectionService:AddTag).
for _, seat in CollectionService:GetTagged("Vehicle") do
	if seat:IsA("VehicleSeat") then
		bindVehicle(seat)
	end
end
CollectionService:GetInstanceAddedSignal("Vehicle"):Connect(function(seat)
	if seat:IsA("VehicleSeat") then
		bindVehicle(seat)
	end
end)
```

The server can't clamp a client-owned assembly reliably (the owner keeps simulating it); treat the clamp as a
signal, log the driver, and move competitive racing to Server Authority. One `Heartbeat` per car is fine for a
handful; for many cars, loop over a registry in one connection.

## 7. Common mistakes

| Mistake | Fix |
|---|---|
| BodyVelocity/BodyGyro/BodyPosition | Mover constraints (§2) |
| Setting `Velocity` / `RotVelocity` | `AssemblyLinearVelocity` / `AssemblyAngularVelocity` or `ApplyImpulse` |
| Physics-critical shared object client-owned | `SetNetworkOwner(nil)` or Server Authority |
| Constraint without Attachment | Add `Attachment0` (and `Attachment1` where needed) |
| Moving welded models with `CFrame` per part | `Model:PivotTo` once |
| Cosmetic parts unanchored and colliding | Anchor / weld + `Massless`, disable collisions/queries |

## 8. 2D games on the 3D engine

The physics engine stays 3D, but a 2D game keeps gravity, collisions, friction, materials, joints and characters
by removing one axis from each assembly (docs: "Use 2D physics in your experience"):

| Constraint | Removes | Keeps |
|---|---|---|
| `PlaneConstraint` (Attachment0 = the shared **PlaneNormal**, Attachment1 = one on the assembly) | movement along the plane's normal | movement within the plane |
| `AlignOrientation` (`Mode` OneAttachment, `AlignType` `PrimaryAxisParallel`, `PrimaryAxis` = the plane's axis, `RigidityEnabled` on) | tilting out of the plane | spinning around the normal |

- One anchored **PlaneNormal** attachment (on the ground part) serves every assembly. Side view: orientation
  `0, -90, 0`, PrimaryAxis `0, 0, 1`, gravity acts in the plane. Top-down: `0, 0, 90`, PrimaryAxis `0, 1, 0`,
  bodies rest on a floor part whose material sets the slowdown.
- Avatars need only the PlaneConstraint (the Humanoid keeps them upright and must turn them left/right):

```luau
--!strict
-- Server: pin every avatar to the level's plane.
local Players = game:GetService("Players")

local planeNormal = workspace:WaitForChild("Level"):WaitForChild("Ground"):WaitForChild("PlaneNormal") :: Attachment

local function constrainToPlane(character: Model)
	local root = character:WaitForChild("HumanoidRootPart", 10)
	if not (root and root:IsA("BasePart")) then
		return
	end
	local attachment = Instance.new("Attachment")
	attachment.Name = "PlaneAttachment"
	attachment.Parent = root
	local plane = Instance.new("PlaneConstraint")
	plane.Attachment0 = planeNormal
	plane.Attachment1 = attachment
	plane.Parent = root
end

local function onPlayerAdded(player: Player)
	player.CharacterAdded:Connect(constrainToPlane)
	if player.Character then
		task.spawn(constrainToPlane, player.Character)
	end
end

Players.PlayerAdded:Connect(onPlayerAdded)
for _, player in Players:GetPlayers() do
	onPlayerAdded(player)
end
```

- 2D art: the part is the collider; put the sprite on it with a `SurfaceGui` + `ImageLabel` (rotates with the
  body), a `BillboardGui` (pixel-aligned and sharper, but never rotates) or a `ScreenGui` placed each frame from
  `Camera:WorldToViewportPoint` (most control, most code). `AlwaysOnTop` keeps exact colors but draws over walls.
- The camera and controls are yours: a fixed-axis camera on the client and input mapped to the plane's axes.

## 9. Units & debugging

- Docs' conversion: 1 stud = 28 cm; default `Workspace.Gravity` = 196.2 studs/s² (≈ 9.81 m/s²). The engine itself
  is unit-free — pick an interpretation and keep it consistent (speeds in studs/s, densities relative to water = 1).
- Constraint visualization: **Show Constraint Details** (Alt+D) and **Show Welds** (Alt+W) draw every attachment,
  constraint and weld; turn them on before blaming the physics.
- Network ownership: Studio can draw colored ownership outlines while playtesting (each client gets its own color
  in a multi-client test, mirrored in the server view) — use it whenever a part "jitters for other players".
- Sleep: assemblies that rest stop simulating until something touches them; a script that writes `CFrame` every
  frame keeps them awake (and costs every frame).
