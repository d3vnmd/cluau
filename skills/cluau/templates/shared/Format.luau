--!strict
--[[
	Format — number and time formatting for UI (pure: unit-tested with Lune, tests/luau/Format.spec.luau).
	Location: ReplicatedStorage/Shared/Format (ModuleScript). Components.formatNumber delegates here.

	Rules a designer would sign off on:
	  • Below 10,000: exact, grouped with commas ("9,999").
	  • From 10,000: one decimal below 100 of a unit ("12.5K", "99.9K"), none from 100 ("125K") — and the
	    rounding never prints "1000K" or "100.0K": it rolls over to the next unit ("1.0M", "100K").
	  • NaN and ±inf never reach the screen ("—" and "∞").
	  • Countdowns use clock style: "4:05", "1:02:03"; never negative.
]]

local Format = {}

local SUFFIXES = { "", "K", "M", "B", "T", "Qa", "Qi", "Sx", "Sp", "Oc", "No", "Dc" }

local function group(whole: number): string
	local digits = string.format("%d", whole)
	local out = digits:reverse():gsub("(%d%d%d)", "%1,"):reverse()
	if out:sub(1, 1) == "," then
		out = out:sub(2)
	end
	return out
end

function Format.number(n: number): string
	if n ~= n then
		return "—"
	end
	if n == math.huge then
		return "∞"
	elseif n == -math.huge then
		return "-∞"
	end
	if n < 0 then
		local positive = Format.number(-n)
		return if positive == "0" then "0" else "-" .. positive
	end
	if n < 10_000 then
		return group(math.floor(n))
	end
	local index = 1
	local value = n
	while value >= 1000 and index < #SUFFIXES do
		value /= 1000
		index += 1
	end
	-- Round the way it will print, then roll over if rounding reached the next threshold.
	local decimals = if value < 100 then 1 else 0
	local factor = 10 ^ decimals
	local rounded = math.floor(value * factor + 0.5) / factor
	if rounded >= 1000 and index < #SUFFIXES then
		rounded /= 1000
		index += 1
		decimals = 1
		rounded = math.floor(rounded * 10 + 0.5) / 10
	elseif rounded >= 100 and decimals == 1 then
		decimals = 0
	end
	return string.format(`%.{decimals}f%s`, rounded, SUFFIXES[index])
end

--- Clock-style countdown: 65 → "1:05", 3723 → "1:02:03". Negative/NaN → "0:00". Rounds up so "0:00" means done.
function Format.clock(seconds: number): string
	if seconds ~= seconds or seconds <= 0 then
		return "0:00"
	end
	local total = math.ceil(seconds)
	if total == math.huge then
		return "∞"
	end
	local hours = total // 3600
	local minutes = (total % 3600) // 60
	local secs = total % 60
	if hours > 0 then
		return string.format("%d:%02d:%02d", hours, minutes, secs)
	end
	return string.format("%d:%02d", minutes, secs)
end

--- Percentages for odds displays: never rounds a non-zero chance to "0%", keeps four significant digits.
function Format.percent(fraction: number): string
	if fraction ~= fraction or fraction <= 0 then
		return "0%"
	end
	if fraction >= 1 then
		return "100%"
	end
	local pct = fraction * 100
	local digits = math.max(0, 3 - math.floor(math.log10(pct)))
	local text = string.format(`%.{digits}f`, pct)
	if digits > 0 then
		text = text:gsub("0+$", ""):gsub("%.$", "")
	end
	return text .. "%"
end

return Format
