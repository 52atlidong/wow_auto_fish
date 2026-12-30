-- Run from the repository root with a Lua 5.1 interpreter.
local events, label, bindings = {}, "", {}
local frame = {}
frame.__index = frame
local function noop() end
for _, key in ipairs({"SetFrameStrata", "SetSize", "SetPoint", "EnableMouse", "SetShown",
    "SetColorTexture", "Show", "Hide", "RegisterForClicks"}) do frame[key] = noop end
function frame:CreateTexture() return self end
function frame:CreateFontString() return self end
function frame:SetText(value) label = value end
function frame:SetFormattedText(fmt, value) label = string.format(fmt, value) end
function frame:RegisterEvent(event) events[event] = self end
frame.RegisterUnitEvent = frame.RegisterEvent
function frame:SetScript(key, fn) self[key] = fn end
function CreateFrame() return setmetatable({}, frame) end
function GetTime() return 1 end
function InCombatLockdown() return false end
function issecretvalue() return false end
function UnitIsDeadOrGhost() return false end
function SetOverrideBinding(_, _, key, value) bindings[key] = value end
SetOverrideBindingSpell, SetOverrideBindingClick = SetOverrideBinding, SetOverrideBinding
function ClearOverrideBindings() bindings = {} end
GameMenuFrame = {IsShown = function() return false end}
C_Spell = {GetSpellName = function() return "钓鱼" end}
C_CVar = {GetCVar = function() return "1" end, SetCVar = noop}
C_Timer = {NewTicker = function() return {Cancel = noop} end}
SlashCmdList = {}
dofile("AutoFishing/AutoFishing.lua")
local function emit(event, ...) events[event]:OnEvent(event, ...) end
emit("PLAYER_LOGIN")
SlashCmdList.AUTOFISHING()
assert(label == "已抛 0 杆" and bindings.F7 == "INTERACTTARGET")
emit("UNIT_SPELLCAST_CHANNEL_START", "player", "unrelated", 42)
assert(label == "已抛 0 杆")
for i = 1, 2 do
    emit("UNIT_SPELLCAST_CHANNEL_START", "player", i, 131476)
    emit("UNIT_SPELLCAST_CHANNEL_START", "player", i, 131476)
    emit("UNIT_SPELLCAST_CHANNEL_STOP", "player", i, 131476)
    assert(label == "已抛 " .. i .. " 杆")
end
SlashCmdList.AUTOFISHING()
assert(bindings.F6 == nil)
SlashCmdList.AUTOFISHING()
assert(label == "已抛 0 杆")
