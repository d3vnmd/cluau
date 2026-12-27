--!strict
-- Untrusted buffer decoded without pcall (SerializationService, Dec 2026).
local SerializationService = game:GetService("SerializationService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

ReplicatedStorage.Remotes.SaveBuild.OnServerEvent:Connect(function(player: Player, payload: unknown)
	if typeof(payload) ~= "buffer" or buffer.len(payload) > 4096 then
		return
	end
	local layout = SerializationService:DeserializeValue(payload) -- expect CL122
	print(player.Name, typeof(layout))
end)
