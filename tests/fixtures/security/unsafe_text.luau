--!strict
local TextService = game:GetService("TextService")
local Players = game:GetService("Players")

local function setSign(player: Player, text: string): string?
	local ok, result = pcall(function()
		return TextService:FilterStringAsync(text, player.UserId) -- expect CL119
	end)
	if not ok then
		return nil
	end
	return result:GetNonChatStringForBroadcastAsync()
end

return { setSign = setSign, Players = Players }
