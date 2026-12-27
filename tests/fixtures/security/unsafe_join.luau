--!strict
-- Gameplay started before the player's device has loaded (pre-roll ads, Dec 2026).
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local function startRound(player: Player) end

Players.PlayerAdded:Connect(function(player) -- expect CL121
	startRound(player)
	player.CharacterAdded:Connect(function(character)
		local shield = Instance.new("ForceField")
		shield.Parent = character
	end)
end)
for _, player in Players:GetPlayers() do
	startRound(player)
end

-- Client half (normally a LocalScript): "I loaded" remote.
if not game:IsLoaded() then -- expect CL120
	game.Loaded:Wait() -- expect CL120
end
ReplicatedStorage.Remotes.ClientLoaded:FireServer()
