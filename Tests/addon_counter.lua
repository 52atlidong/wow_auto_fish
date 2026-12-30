-- Run from the repository root with a Lua 5.1 interpreter.
local events, label, bindings = {}, "", {}
local locale, message, ticker, calibration
local now, dead, skill = 1, false, "Fishing"
local report = print
function print(value) message = value end
function GetLocale() return locale end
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
function CreateFrame(_, name)
    local instance = setmetatable({}, frame)
    if name == "AutoFishingSampleButton" then calibration = instance end
    return instance
end
function GetTime() return now end
function InCombatLockdown() return false end
function issecretvalue() return false end
function UnitIsDeadOrGhost() return dead end
function SetOverrideBinding(_, _, key, value) bindings[key] = value end
SetOverrideBindingSpell, SetOverrideBindingClick = SetOverrideBinding, SetOverrideBinding
function ClearOverrideBindings() bindings = {} end
GameMenuFrame = {IsShown = function() return false end}
C_Spell = {GetSpellName = function() return skill end}
C_CVar = {GetCVar = function() return "1" end, SetCVar = noop}
C_Timer = {
    NewTicker = function(_, callback)
        ticker = callback
        return {Cancel = noop}
    end,
    After = function(_, callback) callback() end,
}
function PlaySoundFile() return false end
local function emit(event, ...) events[event]:OnEvent(event, ...) end

local function check(client, counter, ready, stopped, unavailable, missing, idle, sound)
    locale, events, label, bindings = client, {}, "", {}
    SlashCmdList = {}
    local addon = {}
    for line in io.lines("AutoFishing/AutoFishing.toc") do
        local file = line:match("^([%w_]+%.lua)%s*$")
        if file then
            assert(loadfile("AutoFishing/" .. file))("AutoFishing", addon)
        end
    end
    emit("PLAYER_LOGIN")
    local toggle = SlashCmdList.AUTOFISHING
    assert(SLASH_AUTOFISHING1 == "/afish")
    dead = true
    toggle()
    assert(message:find(unavailable, 1, true))
    dead, skill = false, nil
    toggle()
    assert(message:find(missing, 1, true))
    skill = "Fishing"
    toggle()
    assert(message:find(ready, 1, true) and message:find("/afish", 1, true))
    assert(label == counter:format(0) and bindings.F7 == "INTERACTTARGET")
    emit("UNIT_SPELLCAST_CHANNEL_START", "player", "unrelated", 42)
    assert(label == counter:format(0))
    for i = 1, 2 do
        emit("UNIT_SPELLCAST_CHANNEL_START", "player", i, 131476)
        emit("UNIT_SPELLCAST_CHANNEL_START", "player", i, 131476)
        emit("UNIT_SPELLCAST_CHANNEL_STOP", "player", i, 131476)
        assert(label == counter:format(i))
    end
    toggle()
    assert(bindings.F6 == nil and message == stopped)
    toggle()
    assert(label == counter:format(0))
    now = now + 91
    ticker()
    assert(message:find(idle, 1, true) and bindings.F6 == nil)
    toggle()
    calibration:OnClick()
    assert(message:find(sound, 1, true) and bindings.F6 == nil)
    toggle()
    emit("PLAYER_DEAD")
    assert(message == stopped and bindings.F6 == nil)
    report(client .. " OK")
end

check("zhCN", "已抛 %d 杆", "已就绪", "自动钓鱼：已停止。", "脱战", "未找到", "已恢复设置", "游戏音效")
check("zhTW", "已拋 %d 竿", "已就緒", "自動釣魚：已停止。", "脫離戰鬥", "找不到", "已還原設定", "遊戲音效")
for _, client in ipairs({"enUS", "enGB", "deDE"}) do
    check(client, "Casts: %d", "ready", "AutoFishing stopped.", "out of combat", "Fishing skill",
        "restored your settings", "sound effects")
end
