--!strict
local H = require("./harness")
local T = require("../../skills/cluau/templates/shared/TelemetryLogic")
local describe, it, expect = H.describe, H.it, H.expect

describe("TelemetryLogic.validName", function()
	it("accepts short static names", function()
		expect(T.validName("ShopCheckout")).toBe(true)
		expect(T.validName("Plant Seed")).toBe(true)
		expect(T.validName("v2.round-end_ok")).toBe(true)
	end)
	it("rejects names built from data", function()
		expect(T.validName("Killed_123456789")).toBe(false) -- UserId
		expect(T.validName("Round 1700000000")).toBe(false) -- timestamp
		expect(T.validName("Bought \"Sword\"")).toBe(false) -- quotes
		expect(T.validName(string.rep("a", 51))).toBe(false)
		expect(T.validName("")).toBe(false)
		expect(T.validName(nil)).toBe(false)
	end)
end)

describe("TelemetryLogic.bucket", function()
	it("labels ranges with low cardinality", function()
		local edges = { 1, 10, 50, 100 }
		expect(T.bucket(0, edges)).toBe("<1")
		expect(T.bucket(1, edges)).toBe("1-9")
		expect(T.bucket(37, edges)).toBe("10-49")
		expect(T.bucket(99, edges)).toBe("50-99")
		expect(T.bucket(5000, edges)).toBe("100+")
	end)
	it("treats NaN as below range instead of crashing", function()
		expect(T.bucket(0 / 0, { 1, 2 })).toBe("<1")
	end)
end)

describe("TelemetryLogic.fields", function()
	it("maps up to three values to CustomField keys as strings", function()
		local f = T.fields("Warrior", 10, true) :: { [string]: string }
		expect(f.CustomField01).toBe("Warrior")
		expect(f.CustomField02).toBe("10")
		expect(f.CustomField03).toBe("true")
	end)
	it("returns nil when there are no fields", function()
		expect(T.fields()).toBe(nil)
	end)
end)

describe("TelemetryLogic.budget", function()
	it("refuses new names past a hard limit and warns once", function()
		local warnings = 0
		local budget = T.budget(function()
			warnings += 1
		end)
		for index = 1, 10 do
			expect(budget:admit("funnel", `Funnel{index}`)).toBe(`Funnel{index}`)
		end
		expect(budget:admit("funnel", "Eleventh")).toBe(nil)
		expect(budget:admit("funnel", "Twelfth")).toBe(nil)
		expect(warnings).toBe(1)
		expect(budget:admit("funnel", "Funnel3")).toBe("Funnel3") -- known names still pass
	end)
	it("maps overflow to Other for soft limits", function()
		local budget = T.budget()
		for index = 1, 20 do
			budget:admit("transactionType", `T{index}`)
		end
		expect(budget:admit("transactionType", "Extra")).toBe("Other")
	end)
end)

describe("TelemetryLogic.rateWindow", function()
	it("allows `limit` requests per window and recovers as time passes", function()
		local now = 0
		local window = T.rateWindow(60, function()
			return now
		end)
		for _ = 1, 5 do
			expect(window:tryTake(5)).toBe(true)
		end
		expect(window:tryTake(5)).toBe(false)
		now = 59.9
		expect(window:tryTake(5)).toBe(false)
		now = 60
		expect(window:tryTake(5)).toBe(true)
	end)
	it("stays correct across compaction", function()
		local now = 0
		local window = T.rateWindow(1, function()
			return now
		end)
		for step = 1, 2000 do
			now = step * 0.01
			window:tryTake(1000)
		end
		-- At t = 20 s the last 1 s holds 100 stamps.
		local allowed = 0
		while window:tryTake(1000) do
			allowed += 1
		end
		expect(allowed).toBe(900)
	end)
	it("gives each server a share that grows with players", function()
		expect(T.perMinuteLimit(0)).toBe(T.perMinuteLimit(1))
		expect(T.perMinuteLimit(30) > T.perMinuteLimit(10)).toBe(true)
		expect(T.perMinuteLimit(10) <= 120 + 20 * 10).toBe(true)
	end)
end)
