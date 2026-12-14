--!strict
--[[
	TextRules — pure rules for player-written text (no Instances, no yields; unit-tested with Lune).
	Location: ReplicatedStorage/Shared/TextRules (ModuleScript) — used by PlayerTextService on the server.

	sanitize(raw, maxChars)  validates an untrusted remote argument and normalizes it BEFORE filtering:
	                         string type, valid UTF-8, control characters → spaces, invisible/bidi-override
	                         characters removed (used to dodge filters and spoof names), whitespace collapsed,
	                         trimmed, length counted in characters (not bytes).
	cooldown(interval)       per-key submission limiter that reports how long to wait. Roblox requires one
	                         submission per player per 60 s on every player-editable text surface.
]]

local TextRules = {}

export type Reason = "type" | "encoding" | "empty" | "length"

-- Zero-width, soft hyphen, Mongolian vowel separator, bidi embeddings/overrides/isolates, word joiners, BOM.
local function isInvisible(codepoint: number): boolean
	return codepoint == 0x00AD
		or codepoint == 0x180E
		or (codepoint >= 0x200B and codepoint <= 0x200F)
		or (codepoint >= 0x202A and codepoint <= 0x202E)
		or (codepoint >= 0x2060 and codepoint <= 0x2064)
		or (codepoint >= 0x2066 and codepoint <= 0x2069)
		or codepoint == 0xFEFF
end

local function isControl(codepoint: number): boolean
	return codepoint < 0x20 or codepoint == 0x7F or (codepoint >= 0x80 and codepoint < 0xA0)
end

--- Returns the cleaned text, or nil and a reason. Never trust `raw`: it came from a client.
function TextRules.sanitize(raw: unknown, maxChars: number): (string?, Reason?)
	if type(raw) ~= "string" then
		return nil, "type"
	end
	-- Bound the work before scanning: a UTF-8 character is at most 4 bytes.
	if #raw > maxChars * 4 + 64 then
		return nil, "length"
	end
	if utf8.len(raw) == nil then
		return nil, "encoding"
	end
	local parts: { string } = table.create(#raw)
	for _, codepoint in utf8.codes(raw) do
		if isControl(codepoint) then
			table.insert(parts, " ") -- newlines/tabs too: surfaces are single-line
		elseif not isInvisible(codepoint) then
			table.insert(parts, utf8.char(codepoint))
		end
	end
	local collapsed = string.gsub(table.concat(parts), "%s+", " ")
	local text = string.match(collapsed, "^%s*(.-)%s*$") or ""
	if text == "" then
		return nil, "empty"
	end
	local length = utf8.len(text)
	if length == nil or length > maxChars then
		return nil, "length"
	end
	return text, nil
end

-- ─── cooldown ───────────────────────────────────────────────────────────────

local Cooldown = {}
Cooldown.__index = Cooldown

export type Cooldown = typeof(setmetatable({} :: {
	_interval: number,
	_nextAllowed: { [any]: number },
	_clock: () -> number,
}, Cooldown))

--- `clock` defaults to os.clock; pass a fake clock in tests.
function TextRules.cooldown(interval: number, clock: (() -> number)?): Cooldown
	assert(interval > 0, "interval must be > 0")
	return setmetatable({
		_interval = interval,
		_nextAllowed = {},
		_clock = clock or os.clock,
	}, Cooldown)
end

--- Seconds until `key` may submit again (0 = now).
function Cooldown.remaining(self: Cooldown, key: any): number
	local nextAllowed = self._nextAllowed[key]
	if nextAllowed == nil then
		return 0
	end
	return math.max(0, nextAllowed - self._clock())
end

--- Consumes the slot for `key` if it is free. Returns (allowed, secondsToWait).
function Cooldown.tryConsume(self: Cooldown, key: any): (boolean, number)
	local wait = self:remaining(key)
	if wait > 0 then
		return false, wait
	end
	self._nextAllowed[key] = self._clock() + self._interval
	return true, 0
end

--- Drops expired entries (call periodically). Never clear a key on leave: rejoining must not reset it.
function Cooldown.prune(self: Cooldown)
	local now = self._clock()
	for key, nextAllowed in self._nextAllowed do
		if nextAllowed <= now then
			self._nextAllowed[key] = nil
		end
	end
end

return table.freeze(TextRules)
