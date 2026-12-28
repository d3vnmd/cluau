--!strict
-- Valid, modern Luau that cluau-lint must NOT flag. Guards against false positives.
local Players = game:GetService("Players")
local HttpService = game:GetService("HttpService")
local RunService = game:GetService("RunService")
local TeleportService = game:GetService("TeleportService")
local MarketplaceService = game:GetService("MarketplaceService")

local cube = math.pow(2, 3)
local a, b = unpack({ 1, 2 })
local c, d = table.unpack({ 3, 4 })
local biggest = table.maxn({ 1, 2, 3 })
local half = 7 // 2
local mixed = math.lerp(0, 10, 0.5)
local isBad = math.isnan(0 / 0)
local v = vector.create(1, 2, 3)

for i = 1, 3 do
	if i == 2 then
		continue
	end
end

workspace:RegisterCollisionGroup("Enemies")
workspace:CollisionGroupSetCollidable("Enemies", "Enemies", false)

local function onPlayer(player: Player)
	task.spawn(function()
		local okInfo, info = pcall(MarketplaceService.GetProductInfoAsync, MarketplaceService, 123, Enum.InfoType.Product)
		local okFriend, isFriend = pcall(player.IsFriendsWithAsync, player, 1)
		player:LoadCharacterAsync()
		local options = Instance.new("TeleportOptions")
		options.ReservedServerId = HttpService:GenerateGUID(false)
		pcall(TeleportService.TeleportAsync, TeleportService, 123, { player }, options)
	end)
end
Players.PlayerAdded:Connect(onPlayer)
for _, player in Players:GetPlayers() do
	task.spawn(onPlayer, player)
end

local event = Instance.new("BindableEvent")
event:Fire()
local label = Instance.new("TextLabel")
label.TextWrapped = true
label.Rotation = 5
label.BorderSizePixel = 0
RunService.Heartbeat:Connect(function(dt: number) end)
local now = os.clock()

-- Everyday field names that collide with deprecated datatype aliases (Dec 2026) — never flag these.
local item = { name = "Lantern", unit = "kg", number = 3, p = 1 }
print(item.name, item.unit, item.number, item.p)
local point = { x = 1, y = 2 }
print(point.x + point.y)
-- Valid library calls whose names look like deprecated aliases.
local length = vector.magnitude(vector.create(1, 2, 3))
local halfway = math.lerp(0, 10, 0.5)
-- `const` bindings shipped in Roblox Luau (2026).
const MAX_PETS = 3
print(length, halfway, MAX_PETS)
-- Non-character joints keep C0/C1 (welds, vehicles, custom rigs).
local seatWeld = Instance.new("Weld")
seatWeld.C0 = CFrame.new(0, 1, 0)

-- PreferredInput is the supported way to switch prompts and hover affordances (never flagged)
local UserInputServiceForPrompts = game:GetService("UserInputService")
local function promptKind(): string
	local preferred = UserInputServiceForPrompts.PreferredInput
	if preferred == Enum.PreferredInput.Gamepad then
		return "gamepad"
	elseif preferred == Enum.PreferredInput.Touch then
		return "touch"
	end
	return "keyboard"
end
UserInputServiceForPrompts:GetPropertyChangedSignal("PreferredInput"):Connect(function()
	print(promptKind())
end)

-- AssetId on product info / asset tables is not the deprecated AudioPlayer property (never flagged)
local productInfo = { AssetId = 0 }
productInfo.AssetId = 42
local playerData = { AssetId = 0 }
playerData.AssetId = 7
local themePlayer = Instance.new("AudioPlayer")
themePlayer.Asset = "rbxassetid://1"
if themePlayer.IsReady then
	themePlayer:Play()
end
