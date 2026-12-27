--!strict
--[[
	PresenceGate — start gameplay only once the player can actually see the game.
	Location: ServerScriptService/Services/PresenceGate (ModuleScript). A library, not a service:
	require it from RoundService, onboarding, matchmaking, etc. (no Init/Start; not in Main's SERVICE_ORDER).

	Why (Roblox, Dec 2026): `Players.PlayerAdded` fires when the player STARTS joining. Mobile players in
	free-to-play games can then watch a skippable pre-roll video ad while the game loads behind it.
	`Player.Presence` stays `Enum.PlayerPresence.Loading` until their device has loaded AND the ad has
	ended, then becomes `Enum.PlayerPresence.Connected` (once per join; it never goes back).
	  • A round, timer, tutorial or "first quest" started on PlayerAdded runs while they watch an ad.
	  • A client "I loaded" RemoteEvent (game.Loaded / game:IsLoaded()) fires BEFORE the ad ends and can be
	    spoofed by exploiters; Presence is set by the server.
	  • Spawn invincibility to "cover loading" is not needed: keep un-connected players in a neutral
	    lobby/spectate state instead.
	Presence does NOT wait for assets or streamed Workspace content — keep any ContentProvider:PreloadAsync
	or RequestStreamAroundAsync step you already have.

	Characters: with Players.CharacterAutoLoads = true the first character can appear before or after the
	player becomes Connected. Use `WhenReady` for code that needs both. To spawn the character only once
	the device has loaded, call `PresenceGate.UseManualSpawning()` at startup (you then own respawns).

	Test: Studio → Test → Player Emulator → "Show Preroll Ad", then Play. Without it, Studio players are
	Connected almost immediately, so the bug never shows in normal playtests.
]]

local Players = game:GetService("Players")

local RESPAWN_FALLBACK_SECONDS = 5

local PresenceGate = {}

export type Cancel = () -> ()

local function noop() end

function PresenceGate.IsConnected(player: Player): boolean
	return player.Presence == Enum.PlayerPresence.Connected
end

-- Players who are in the server AND have finished loading (use instead of Players:GetPlayers()
-- wherever "who can play right now" matters: round rosters, matchmaking, AFK checks).
function PresenceGate.ConnectedPlayers(): { Player }
	local list = {}
	for _, player in Players:GetPlayers() do
		if PresenceGate.IsConnected(player) then
			table.insert(list, player)
		end
	end
	return list
end

-- Runs `callback(player)` exactly once, when the player is Connected (on the next resumption cycle if
-- they already are). Never runs for a player who leaves first. Returns a function that cancels it.
function PresenceGate.OnConnected(player: Player, callback: (Player) -> ()): Cancel
	if PresenceGate.IsConnected(player) then
		local cancelled = false
		task.defer(function()
			if not cancelled and player.Parent == Players then
				callback(player)
			end
		end)
		return function()
			cancelled = true
		end
	end

	local presenceConnection: RBXScriptConnection? = nil
	local ancestryConnection: RBXScriptConnection? = nil
	local function cancel()
		if presenceConnection then
			presenceConnection:Disconnect()
			presenceConnection = nil
		end
		if ancestryConnection then
			ancestryConnection:Disconnect()
			ancestryConnection = nil
		end
	end
	presenceConnection = player:GetPropertyChangedSignal("Presence"):Connect(function()
		if presenceConnection ~= nil and PresenceGate.IsConnected(player) then
			cancel()
			if player.Parent == Players then
				callback(player)
			end
		end
	end)
	ancestryConnection = player.AncestryChanged:Connect(function()
		if player.Parent ~= Players then
			cancel() -- left while still loading / watching the ad
		end
	end)
	return cancel
end

-- Runs `callback(player, character)` once the player is Connected AND has a character (whichever comes
-- later). Use for "teleport to the start area", "show the tutorial arrow", "start the first quest".
function PresenceGate.WhenReady(player: Player, callback: (Player, Model) -> ()): Cancel
	local characterConnection: RBXScriptConnection? = nil
	local done = false
	local cancelPresence: Cancel = noop
	local function cancel()
		done = true
		cancelPresence()
		if characterConnection then
			characterConnection:Disconnect()
			characterConnection = nil
		end
	end
	cancelPresence = PresenceGate.OnConnected(player, function()
		if done then
			return
		end
		local character = player.Character
		if character ~= nil and character.Parent ~= nil then
			done = true
			callback(player, character)
			return
		end
		characterConnection = player.CharacterAdded:Connect(function(newCharacter)
			if done then
				return
			end
			cancel()
			callback(player, newCharacter)
		end)
	end)
	return cancel
end

local manualSpawning = false

local function spawnCharacter(player: Player)
	if player.Parent ~= Players then
		return
	end
	local ok, err = pcall(player.LoadCharacterAsync, player)
	if not ok then
		warn(`[PresenceGate] LoadCharacterAsync failed for {player.Name}: {err}`)
	end
end

local function watchDeaths(player: Player)
	player.CharacterAdded:Connect(function(character)
		local humanoid = character:WaitForChild("Humanoid", 10)
		if humanoid == nil or not humanoid:IsA("Humanoid") then
			return
		end
		humanoid.Died:Once(function()
			local delaySeconds = Players.RespawnTime
			task.delay(if delaySeconds > 0 then delaySeconds else RESPAWN_FALLBACK_SECONDS, function()
				-- Only respawn if nothing else (a round system, a menu) already gave them a new character.
				if player.Character == character then
					spawnCharacter(player)
				end
			end)
		end)
	end)
end

-- Opt-in: no character until the device has loaded (nothing to kill, push or grief during the ad).
-- Turns off CharacterAutoLoads, spawns on Connected and respawns after Players.RespawnTime.
-- Call once from the server bootstrap BEFORE players can join (top of Main, or a service's Init).
function PresenceGate.UseManualSpawning()
	if manualSpawning then
		return
	end
	manualSpawning = true
	Players.CharacterAutoLoads = false
	local function onPlayerAdded(player: Player)
		watchDeaths(player)
		PresenceGate.OnConnected(player, spawnCharacter)
	end
	Players.PlayerAdded:Connect(onPlayerAdded)
	for _, player in Players:GetPlayers() do
		task.spawn(onPlayerAdded, player)
	end
end

return PresenceGate
