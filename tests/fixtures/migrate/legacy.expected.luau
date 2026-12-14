-- 2018-style script
local Players = game:GetService("Players")
local part = workspace.Part
task.wait(1)
task.spawn(function() print("hi") end)
task.delay(2, function() end)
part.Touched:Connect(function(hit) end)
local kids = part:GetChildren()
local c = part:FindFirstChild("Child")
if c and c:IsA("BasePart") then c:Destroy() end
local copy = part:Clone()
workspace.Model:PivotTo(CFrame.new())
local pivot = workspace.Model:GetPivot()
local params = RaycastParams.new()
params.FilterType = Enum.RaycastFilterType.Exclude
local player = Players.LocalPlayer
player:LoadCharacterAsync()
local isFriend = player:IsFriendsWithAsync(1)
local n = #kids
local body = Instance.new("BodyVelocity")
print("wait(1) in a string stays") -- and wait(2) in a comment stays

-- Datatype aliases deprecated Dec 2026
local function aim(root: BasePart, target: BasePart, cam: Camera)
	local gap = (target.Position - root.Position).Magnitude
	local heading = (target.Position - root.Position).Unit
	local at = root.CFrame.Position
	local height = root.Position.Y + root.Size.Y
	local forward = cam.CFrame.LookVector
	local localOffset = root.CFrame:ToObjectSpace(target.CFrame):Inverse()
	local stats = { unit = "studs", p = 1 }
	return gap, heading, at, height, forward, localOffset, stats.unit
end
