--!strict
--[[
	TelemetryService — the one door to AnalyticsService. Studios measure every loop before tuning it:
	onboarding drop-off (FTUE), shop conversion, currency sources vs sinks, level difficulty.
	Location: ServerScriptService/Services/TelemetryService (ModuleScript) — FIRST in SERVICE_ORDER.
	Depends on: Shared/TelemetryLogic

	Why a wrapper instead of calling AnalyticsService directly:
	  • Events only work on the server in PUBLISHED games — in Studio this prints instead (set VERBOSE).
	  • Names must be static: `LogCustomEvent(p, "Killed_" .. enemy)` burns the 100-name limit in a day.
	    Fixed names + custom fields instead; TelemetryLogic.validName/budget catch the mistake.
	  • Each server stays inside its share of 120 + 20 × CCU requests/minute; drops are counted, not silent.
	  • Every call is pcall'd: analytics must never break gameplay.

	Errors and crashes: do NOT build a remote for client errors. Roblox already collects server AND client
	errors with stack traces (Creator Hub → Monitoring → Error Report, with ignore/group rules) and per-session
	client logs (Monitoring → Observability). Watch Error Report after every publish ("New errors since").

	Usage (from other services):
		local Telemetry = require(script.Parent.TelemetryService)
		Telemetry.Onboarding(player, 2, "Planted first seed")
		local checkout = Telemetry.FunnelStart(player, "ShopCheckout")       -- recurring funnel
		Telemetry.FunnelStep(player, "ShopCheckout", checkout, 2, "Viewed item")
		Telemetry.Economy(player, "Sink", "Coins", 250, newBalance, "Shop", "IronSword")
		Telemetry.Custom(player, "BossDefeated", 1, Telemetry.fields("Boss - Golem", Telemetry.bucket(secs, { 0, 30, 60, 120 })))
]]

local AnalyticsService = game:GetService("AnalyticsService")
local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local TelemetryLogic = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("TelemetryLogic"))

-- Print every event in Studio (events are never sent from Studio).
local VERBOSE = true
local IS_STUDIO = RunService:IsStudio()

local budget = TelemetryLogic.budget(warn)
local rate = TelemetryLogic.rateWindow(60)
local dropped = 0
-- One-time funnel: log each onboarding step once per player per session (Roblox keeps the progress).
local onboardingLogged: { [Player]: { [number]: boolean } } = {}

local TelemetryService = {}

-- Re-exported helpers so callers don't need a second require.
TelemetryService.fields = TelemetryLogic.fields
TelemetryService.bucket = TelemetryLogic.bucket

export type Fields = { [string]: string }?

-- Sends one event: rate limit, Studio short-circuit, pcall. `describe` is only built when printing.
local function send(describe: () -> string, call: () -> ())
	if IS_STUDIO then
		if VERBOSE then
			print(`[Telemetry] {describe()}`)
		end
		return
	end
	if not rate:tryTake(TelemetryLogic.perMinuteLimit(#Players:GetPlayers())) then
		dropped += 1
		return
	end
	local ok, err = pcall(call)
	if not ok then
		warn(`[Telemetry] {describe()} failed: {err}`)
	end
end

local function checkName(kind: string, name: string): boolean
	if TelemetryLogic.validName(name) then
		return true
	end
	warn(`[Telemetry] invalid {kind} name "{name}" — use a short fixed name; put variable data in fields`)
	return false
end

--- FTUE steps 1, 2, 3… in order. Logged once per player per session.
function TelemetryService.Onboarding(player: Player, step: number, stepName: string, fields: Fields)
	local logged = onboardingLogged[player]
	if logged == nil or logged[step] or not checkName("onboarding step", stepName) then
		return
	end
	logged[step] = true
	send(function()
		return `onboarding {step} "{stepName}" ({player.Name})`
	end, function()
		AnalyticsService:LogOnboardingFunnelStepEvent(player, step, stepName, fields)
	end)
end

--- Starts one attempt of a recurring funnel (shop visit, round, crafting). Returns its session id.
function TelemetryService.FunnelStart(player: Player, funnelName: string, stepName: string?, fields: Fields): string
	local sessionId = HttpService:GenerateGUID(false)
	TelemetryService.FunnelStep(player, funnelName, sessionId, 1, stepName or "Start", fields)
	return sessionId
end

function TelemetryService.FunnelStep(player: Player, funnelName: string, sessionId: string, step: number, stepName: string, fields: Fields)
	if not (checkName("funnel", funnelName) and checkName("funnel step", stepName)) then
		return
	end
	if budget:admit("funnel", funnelName) == nil or step < 1 or step > 100 then
		return
	end
	send(function()
		return `funnel {funnelName} #{step} "{stepName}" ({player.Name})`
	end, function()
		AnalyticsService:LogFunnelStepEvent(player, funnelName, sessionId, step, stepName, fields)
	end)
end

--- Currency moved. `flow`: "Source" (earned/bought) or "Sink" (spent). `endingBalance` = balance AFTER.
--- transactionType: prefer Enum.AnalyticsEconomyTransactionType names (IAP, Shop, Gameplay,
--- ContextualPurchase, TimedReward, Onboarding); custom ones count toward the 20-type limit.
function TelemetryService.Economy(
	player: Player,
	flow: "Source" | "Sink",
	currency: string,
	amount: number,
	endingBalance: number,
	transactionType: string,
	itemSku: string?,
	fields: Fields
)
	if amount <= 0 or amount ~= amount or not checkName("currency", currency) then
		return
	end
	if budget:admit("currency", currency) == nil then
		return
	end
	local transaction = budget:admit("transactionType", transactionType) :: string -- soft limit: never nil
	local sku = if itemSku then budget:admit("itemSku", itemSku) else nil
	local flowType = if flow == "Source" then Enum.AnalyticsEconomyFlowType.Source else Enum.AnalyticsEconomyFlowType.Sink
	send(function()
		return `economy {flow} {amount} {currency} → {endingBalance} [{transaction}/{sku or "-"}] ({player.Name})`
	end, function()
		-- itemSku is optional: omitted shows "N/A" on the dashboard (an empty string would be a bogus SKU).
		AnalyticsService:LogEconomyEvent(player, flowType, currency, amount, endingBalance, transaction, sku :: any, fields)
	end)
end

--- Level/stage progression: "Start" | "Complete" | "Fail".
function TelemetryService.Progression(player: Player, path: string, status: "Start" | "Complete" | "Fail", level: number, levelName: string?, fields: Fields)
	if not checkName("progression path", path) then
		return
	end
	local name = levelName or `Level {level}`
	send(function()
		return `progression {path} {status} {level} ({player.Name})`
	end, function()
		if status == "Start" then
			AnalyticsService:LogProgressionStartEvent(player, path, level, name, fields)
		elseif status == "Complete" then
			AnalyticsService:LogProgressionCompleteEvent(player, path, level, name, fields)
		else
			AnalyticsService:LogProgressionFailEvent(player, path, level, name, fields)
		end
	end)
end

--- Anything else worth a chart. `value` aggregates (sum/avg/max) — batch counts (e.g. 10 kills) to save quota.
function TelemetryService.Custom(player: Player, eventName: string, value: number?, fields: Fields)
	if not checkName("event", eventName) or budget:admit("eventName", eventName) == nil then
		return
	end
	send(function()
		return `custom {eventName} = {value or 1} ({player.Name})`
	end, function()
		AnalyticsService:LogCustomEvent(player, eventName, value or 1, fields)
	end)
end

function TelemetryService.Init()
	-- Shows up in Observability → Server Management logs; ties incidents to a datacenter.
	if not IS_STUDIO then
		print(`[Telemetry] server {game.JobId} in region {game.ServerRegion}`)
	end
end

function TelemetryService.Start()
	local function onPlayerAdded(player: Player)
		onboardingLogged[player] = {}
	end
	Players.PlayerAdded:Connect(onPlayerAdded)
	for _, player in Players:GetPlayers() do
		onPlayerAdded(player)
	end
	Players.PlayerRemoving:Connect(function(player)
		onboardingLogged[player] = nil
	end)
	task.spawn(function()
		while true do
			task.wait(60)
			if dropped > 0 then
				warn(`[Telemetry] dropped {dropped} events in the last minute (rate share exceeded) — batch with values`)
				dropped = 0
			end
		end
	end)
end

return TelemetryService
