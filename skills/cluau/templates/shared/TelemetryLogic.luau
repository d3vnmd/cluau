--!strict
--[[
	TelemetryLogic — pure guards for AnalyticsService (no Instances, no yields; unit-tested with Lune).
	Location: ReplicatedStorage/Shared/TelemetryLogic (ModuleScript) — used by TelemetryService on the server.

	AnalyticsService limits (creator-docs production/analytics/event-types, 2026-12). They are per GAME and
	reset daily; going over silently drops events or lumps them into "Other", so dashboards lie:
	  requests           120 + 20 × CCU per minute (all servers together)
	  custom eventNames  100        funnels 10, steps per funnel 100       currencies 10
	  transactionTypes   20 → "Other"     itemSkus 100 → "Other"     custom-field values 8,000 → "Other"
	A per-server budget cannot see other servers; its job is to catch the real bug — names built from data
	(`"Killed_" .. enemyName`, `"Level" .. n`) — and to keep this server inside its share of the rate limit.
]]

local TelemetryLogic = {}

-- Distinct values allowed per category on one server before we refuse (hard) or warn (soft).
TelemetryLogic.LIMITS = table.freeze({
	eventName = { max = 100, overflow = "refuse" },
	funnel = { max = 10, overflow = "refuse" },
	currency = { max = 10, overflow = "refuse" },
	transactionType = { max = 20, overflow = "other" },
	itemSku = { max = 100, overflow = "other" },
	fieldValue = { max = 8000, overflow = "other" },
})

export type Category = "eventName" | "funnel" | "currency" | "transactionType" | "itemSku" | "fieldValue"

-- Names are dashboard labels: short, stable, no player data. Letters, digits, space, . _ - only.
local NAME_PATTERN = "^[%w][%w _%.%-]*$"
local MAX_NAME_LENGTH = 50

--- True if `name` is a safe, static-looking analytics name.
function TelemetryLogic.validName(name: unknown): boolean
	if type(name) ~= "string" or #name == 0 or #name > MAX_NAME_LENGTH then
		return false
	end
	if string.match(name, NAME_PATTERN) == nil then
		return false
	end
	-- 4+ consecutive digits almost always means an id, a UserId or a timestamp was concatenated in.
	return string.find(name, "%d%d%d%d") == nil
end

--- Buckets a number into a low-cardinality label: bucket(37, {1, 10, 50, 100}) → "10-49"; ≥ last → "100+".
function TelemetryLogic.bucket(value: number, edges: { number }): string
	assert(#edges > 0, "bucket needs at least one edge")
	if value ~= value or value < edges[1] then
		return `<{edges[1]}`
	end
	for index = 1, #edges - 1 do
		if value < edges[index + 1] then
			return `{edges[index]}-{edges[index + 1] - 1}`
		end
	end
	return `{edges[#edges]}+`
end

--- Builds the customFields dictionary (max 3, string values). Extra values are an error, not dropped.
function TelemetryLogic.fields(a: unknown?, b: unknown?, c: unknown?): { [string]: string }?
	if a == nil and b == nil and c == nil then
		return nil
	end
	local result: { [string]: string } = {}
	if a ~= nil then
		result.CustomField01 = tostring(a)
	end
	if b ~= nil then
		result.CustomField02 = tostring(b)
	end
	if c ~= nil then
		result.CustomField03 = tostring(c)
	end
	return result
end

-- ─── cardinality budget ─────────────────────────────────────────────────────

local Budget = {}
Budget.__index = Budget

export type Budget = typeof(setmetatable({} :: {
	_seen: { [string]: { [string]: true } },
	_counts: { [string]: number },
	_warned: { [string]: boolean },
	_onWarn: (message: string) -> (),
}, Budget))

function TelemetryLogic.budget(onWarn: ((message: string) -> ())?): Budget
	return setmetatable({
		_seen = {},
		_counts = {},
		_warned = {},
		_onWarn = onWarn or function(_message: string) end,
	}, Budget)
end

--- Returns the value to send ("Other" when a soft limit overflowed) or nil when the event must be dropped.
function Budget.admit(self: Budget, category: Category, value: string): string?
	local limit = (TelemetryLogic.LIMITS :: { [Category]: { max: number, overflow: string } })[category]
	local seen = self._seen[category]
	if seen == nil then
		seen = {}
		self._seen[category] = seen
	end
	if seen[value] then
		return value
	end
	local count = self._counts[category] or 0
	if count >= limit.max then
		if not self._warned[category] then
			self._warned[category] = true
			self._onWarn(
				`[Telemetry] more than {limit.max} distinct {category} values on this server (latest "{value}") — `
					.. "names are being built from data; use a fixed name + a custom field"
			)
		end
		return if limit.overflow == "other" then "Other" else nil
	end
	seen[value] = true
	self._counts[category] = count + 1
	return value
end

-- ─── per-server rate window ─────────────────────────────────────────────────

local RateWindow = {}
RateWindow.__index = RateWindow

export type RateWindow = typeof(setmetatable({} :: {
	_window: number,
	_stamps: { number },
	_head: number,
	_clock: () -> number,
}, RateWindow))

--- Sliding window of `window` seconds. `clock` defaults to os.clock (fake it in tests).
function TelemetryLogic.rateWindow(window: number, clock: (() -> number)?): RateWindow
	return setmetatable({ _window = window, _stamps = {}, _head = 1, _clock = clock or os.clock }, RateWindow)
end

--- Records one request if fewer than `limit` happened in the window. Returns whether it was allowed.
function RateWindow.tryTake(self: RateWindow, limit: number): boolean
	local now = self._clock()
	local stamps = self._stamps
	local head = self._head
	while head <= #stamps and now - stamps[head] >= self._window do
		head += 1
	end
	-- Compact occasionally so the array doesn't grow forever.
	if head > 256 then
		table.move(stamps, head, #stamps, 1)
		for index = #stamps - head + 2, #stamps do
			stamps[index] = nil
		end
		head = 1
	end
	self._head = head
	if #stamps - head + 1 >= limit then
		return false
	end
	table.insert(stamps, now)
	return true
end

--- This server's fair share of the game-wide limit (120 + 20 × CCU per minute), with headroom.
function TelemetryLogic.perMinuteLimit(playersOnServer: number): number
	return math.floor(0.8 * (20 * math.max(playersOnServer, 1) + 6))
end

return table.freeze(TelemetryLogic)
