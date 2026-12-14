--!strict
--[[
	PlayerTextService — every piece of player-written text that OTHER players can see
	(signs, pet names, plot names, titles, boards). One service, so no surface is ever missed.
	Location: ServerScriptService/Services/PlayerTextService (ModuleScript)
	Depends on: DataService, Shared/{Net, TextRules}

	Roblox's rules (creator-docs: ui/text-filtering, ui/temporary-limits — 2026-11):
	  • Filter on the SERVER: TextService:FilterStringAsync(text, authorUserId) →
	    GetNonChatStringForBroadcastAsync() for text everyone sees. On any failure show NOTHING.
	  • One submission per player per 60 s on every surface, enforced on the server. Otherwise players
	    chat through the surface, Roblox detects chat outside TextChatService and rate-limits ALL text in
	    the game for at least 24 h (players see ⏱️⏱️⏱️).
	  • Store the sanitized RAW text and re-filter it when its author joins (the author must be in the
	    server to filter; filter rules change). Never store or show filtered text as the source of truth.
	  • If players should talk to each other, that is chat: use TextChatService, not a surface.

	Clients read the filtered text from the AUTHOR's Player attribute `Text_<Surface>` (replicates to
	everyone; nil = show the default label). Example display code:
		local function petLabel(owner: Player): string
			return owner:GetAttribute("Text_PetName") or "Pet"
		end
]]

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TextService = game:GetService("TextService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Net = require(Shared:WaitForChild("Net"))
local TextRules = require(Shared:WaitForChild("TextRules"))
local DataService = require(script.Parent:WaitForChild("DataService"))

type Surface = {
	maxChars: number,
	persist: boolean, -- saved in the profile (Data.Texts) and re-filtered on join
}

-- Every player-editable text surface in the game. Adding a feature with player text = adding a row here.
local SURFACES: { [string]: Surface } = {
	PetName = { maxChars = 20, persist = true },
	Sign = { maxChars = 60, persist = false },
}

-- Roblox's limit for non-chat text surfaces. Do not lower it.
local SUBMIT_INTERVAL = 60
local MAX_SURFACE_NAME = 32

local cooldown = TextRules.cooldown(SUBMIT_INTERVAL)
-- Per player and surface: a counter that lets a slow filter call notice it was superseded.
local generations: { [Player]: { [string]: number } } = {}

local PlayerTextService = {}

local function notify(player: Player, kind: "success" | "error", text: string)
	Net.event("Notify"):FireClient(player, { kind = kind, text = text })
end

local function attributeName(surfaceName: string): string
	return `Text_{surfaceName}`
end

-- Yields. Returns nil when filtering failed — callers must then show nothing.
local function filterForEveryone(text: string, authorUserId: number): string?
	local ok, result = pcall(function()
		local filterResult = TextService:FilterStringAsync(text, authorUserId)
		return filterResult:GetNonChatStringForBroadcastAsync()
	end)
	if ok and type(result) == "string" then
		return result
	end
	if not ok then
		warn(`[PlayerTextService] filter failed: {result}`)
	end
	return nil
end

-- Filters `text` and publishes it on the author's attribute. Returns the filtered text (nil = hidden).
local function publish(player: Player, surfaceName: string, text: string): string?
	local perPlayer = generations[player]
	if perPlayer == nil then
		return nil
	end
	local generation = (perPlayer[surfaceName] or 0) + 1
	perPlayer[surfaceName] = generation

	local filtered = filterForEveryone(text, player.UserId)

	-- The filter yielded: drop the result if the player left or submitted newer text meanwhile.
	if generations[player] ~= perPlayer or perPlayer[surfaceName] ~= generation then
		return nil
	end
	player:SetAttribute(attributeName(surfaceName), filtered) -- nil on failure: show nothing
	return filtered
end

local function onSubmitText(player: Player, surfaceName: unknown, rawText: unknown)
	if type(surfaceName) ~= "string" or #surfaceName > MAX_SURFACE_NAME then
		return
	end
	local surface = SURFACES[surfaceName]
	if surface == nil then
		return
	end
	local text, reason = TextRules.sanitize(rawText, surface.maxChars)
	if text == nil then
		if reason == "length" then
			notify(player, "error", `Keep it to {surface.maxChars} characters.`)
		end
		return
	end
	if surface.persist and not DataService.IsActive(player) then
		return -- profile not loaded yet: don't burn the player's cooldown
	end

	-- Cooldown is keyed by UserId (not Player) so leaving and rejoining does not reset it.
	local allowed, wait = cooldown:tryConsume(`{player.UserId}:{surfaceName}`)
	if not allowed then
		notify(player, "error", `You can change this again in {math.ceil(wait)} s.`)
		return
	end

	if surface.persist then
		DataService.Update(player, function(data)
			data.Texts[surfaceName] = text
		end)
	end
	if publish(player, surfaceName, text) == nil and generations[player] ~= nil then
		notify(player, "error", "We couldn't check that text right now. Try again in a minute.")
	end
end

local function onPlayerAdded(player: Player)
	generations[player] = {}
	local profile = DataService.WaitForProfile(player, 60)
	if profile == nil or generations[player] == nil then
		return
	end
	-- Re-filter saved text now that its author is in the server. Re-sanitize: old saves may predate rules.
	for surfaceName, savedText in profile.Data.Texts do
		local surface = SURFACES[surfaceName]
		if surface and surface.persist then
			local text = TextRules.sanitize(savedText, surface.maxChars)
			if text then
				task.spawn(publish, player, surfaceName, text)
			end
		end
	end
end

--- The filtered text currently shown for `player` on `surfaceName` (nil = nothing shown).
function PlayerTextService.Get(player: Player, surfaceName: string): string?
	local value = player:GetAttribute(attributeName(surfaceName))
	return if type(value) == "string" then value else nil
end

--- Clears a surface (moderation tools, or the owner resetting a name). Does not touch the cooldown.
function PlayerTextService.Clear(player: Player, surfaceName: string)
	local perPlayer = generations[player]
	if perPlayer then
		perPlayer[surfaceName] = (perPlayer[surfaceName] or 0) + 1 -- cancels any filter in flight
	end
	player:SetAttribute(attributeName(surfaceName), nil)
	local surface = SURFACES[surfaceName]
	if surface and surface.persist then
		DataService.Update(player, function(data)
			data.Texts[surfaceName] = nil
		end)
	end
end

function PlayerTextService.Init() end

function PlayerTextService.Start()
	Net.event("SubmitText").OnServerEvent:Connect(onSubmitText)
	Players.PlayerAdded:Connect(onPlayerAdded)
	Players.PlayerRemoving:Connect(function(player)
		generations[player] = nil
	end)
	for _, player in Players:GetPlayers() do
		task.spawn(onPlayerAdded, player)
	end
	task.spawn(function()
		while true do
			task.wait(SUBMIT_INTERVAL * 2)
			cooldown:prune()
		end
	end)
end

return PlayerTextService
