local messages = {
    enUS = {
        casts = "Casts: %d",
        ready = "AutoFishing is ready. Type /afish again to stop.",
        stopped = "AutoFishing stopped.",
        unavailable = "AutoFishing requires you to be alive and out of combat.",
        missingSkill = "AutoFishing could not find the Fishing skill.",
        idle = "AutoFishing restored your settings after 90 seconds without fishing.",
        sampleFailed = "AutoFishing could not play the bobber sound. Check your sound effects settings.",
    },
    zhCN = {
        casts = "已抛 %d 杆",
        ready = "自动钓鱼已就绪，再次输入 /afish 可停止。",
        stopped = "自动钓鱼：已停止。",
        unavailable = "自动钓鱼：请在脱战且存活时开始。",
        missingSkill = "自动钓鱼：未找到钓鱼技能。",
        idle = "自动钓鱼：90 秒没有钓鱼活动，已恢复设置。",
        sampleFailed = "自动钓鱼：客户端未能播放鱼漂样本，请检查游戏音效。",
    },
    zhTW = {
        casts = "已拋 %d 竿",
        ready = "自動釣魚已就緒，再次輸入 /afish 可停止。",
        stopped = "自動釣魚：已停止。",
        unavailable = "自動釣魚：請在脫離戰鬥且存活時開始。",
        missingSkill = "自動釣魚：找不到釣魚技能。",
        idle = "自動釣魚：90 秒內沒有釣魚活動，已還原設定。",
        sampleFailed = "自動釣魚：無法播放浮標音效，請檢查遊戲音效設定。",
    },
}
local text = messages[GetLocale()] or messages.enUS

local owner = CreateFrame("Frame")
local marker = CreateFrame("Frame", nil, UIParent)
marker:SetFrameStrata("TOOLTIP")
marker:SetSize(108, 28)
marker:SetPoint("TOPLEFT", UIParent, "TOPLEFT", 32, -48)
marker:EnableMouse(false)
marker:Hide()

local function tile(x, r, g, b)
    local texture = marker:CreateTexture(nil, "OVERLAY")
    texture:SetPoint("TOPLEFT", x, 0)
    texture:SetSize(36, 28)
    texture:SetColorTexture(r, g, b, 1)
    return texture
end

-- The desktop helper finds this pair, then reads the RGB bits of the third tile.
tile(0, 1, 0, 1)
tile(36, 0, 1, 1)
local statusTile = tile(72, 1, 0, 0)
local castLabel = marker:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
castLabel:SetPoint("LEFT", marker, "RIGHT", 8, 0)
local casts = 0
local READY, CHANNEL, LOOT, WAIT = 1, 2, 3, 4
local samples = {569285, 568970, 569044}
local fishingSpells = {[7620] = true, [131474] = true, [131476] = true, [131490] = true}
local settings = {
    SoftTargetInteract = "3", SoftTargetInteractRange = "30", SoftTargetInteractArc = "2",
    autoLootDefault = "1", Sound_EnableAllSound = "1", Sound_EnableSFX = "1",
    Sound_EnableMusic = "0", Sound_EnableAmbience = "0", Sound_EnableDialog = "0",
}
local active, cleanupPending, ticker, calibrating, sampleHandle, lineOut, lootOpen
local state, epoch, readyAt, lastLineAt, lastActivity = WAIT, 0, 0, -100, 0

local function paint(value)
    state = value
    statusTile:SetColorTexture(value % 2, math.floor(value / 2) % 2, math.floor(value / 4), 1)
end

local function temporarySetting(name, value)
    local before = C_CVar.GetCVar(name)
    if before and tonumber(before) ~= tonumber(value) then
        AutoFishingRestore[name] = {before, value}
        C_CVar.SetCVar(name, value)
    end
end

local function restore()
    ClearOverrideBindings(owner)
    for name, pair in pairs(AutoFishingRestore or {}) do
        if type(pair) == "table" and tonumber(C_CVar.GetCVar(name)) == tonumber(pair[2]) then
            C_CVar.SetCVar(name, pair[1])
        end
    end
    AutoFishingRestore = {}
    cleanupPending = false
end

local function endSample()
    if sampleHandle then
        StopSound(sampleHandle)
        sampleHandle = nil
    end
end

local function stop(message)
    active = false
    epoch = epoch + 1
    calibrating, lineOut, lootOpen = false, false, false
    marker:Hide()
    endSample()
    if ticker then ticker:Cancel(); ticker = nil end
    if InCombatLockdown() then cleanupPending = true else restore() end
    if message then print(message) end
end

local function update()
    if GetTime() - lastActivity > 90 then
        stop(text.idle)
        return
    end
    local typing = GetCurrentKeyBoardFocus and GetCurrentKeyBoardFocus()
    marker:SetShown(not typing and not GameMenuFrame:IsShown() and not UnitIsDeadOrGhost("player"))
    if not calibrating and not lineOut and not lootOpen and GetTime() >= readyAt then
        paint(READY)
    end
end

local calibrateButton = CreateFrame("Button", "AutoFishingSampleButton", UIParent)
calibrateButton:SetSize(1, 1)
calibrateButton:RegisterForClicks("AnyDown", "AnyUp")
calibrateButton:SetScript("OnClick", function()
    if not active or state ~= READY or InCombatLockdown() then return end
    calibrating = true
    lastActivity = GetTime()
    local generation = epoch
    local function sample(index)
        if generation ~= epoch then return end
        endSample()
        if index > #samples then
            calibrating = false
            paint(READY)
            return
        end
        paint(4 + index)
        C_Timer.After(0.55, function()
            if generation ~= epoch then return end
            local played, handle = PlaySoundFile(samples[index], "SFX")
            sampleHandle = handle
            if not played then stop(text.sampleFailed) end
        end)
        C_Timer.After(2.0, function() sample(index + 1) end)
    end
    sample(1)
end)

local function start()
    if InCombatLockdown() or UnitIsDeadOrGhost("player") then
        print(text.unavailable)
        return
    end
    local name = C_Spell.GetSpellName(131474) or C_Spell.GetSpellName(7620)
    if not name then print(text.missingSkill) return end
    restore()
    for key, value in pairs(settings) do temporarySetting(key, value) end
    if tonumber(C_CVar.GetCVar("Sound_MasterVolume")) == 0 then temporarySetting("Sound_MasterVolume", "0.25") end
    if tonumber(C_CVar.GetCVar("Sound_SFXVolume")) == 0 then temporarySetting("Sound_SFXVolume", "0.5") end
    SetOverrideBindingSpell(owner, true, "F6", name)
    SetOverrideBinding(owner, true, "F7", "INTERACTTARGET")
    SetOverrideBindingClick(owner, true, "F8", "AutoFishingSampleButton")
    active, calibrating, lineOut, lootOpen = true, false, false, false
    casts = 0
    castLabel:SetFormattedText(text.casts, casts)
    readyAt, lastLineAt = 0, -100
    lastActivity = GetTime()
    paint(READY)
    update()
    ticker = C_Timer.NewTicker(0.1, update)
    print(text.ready)
end

SLASH_AUTOFISHING1 = "/afish"
SlashCmdList.AUTOFISHING = function()
    if active then stop(text.stopped) else start() end
end

for _, event in ipairs({"PLAYER_LOGIN", "PLAYER_LOGOUT", "PLAYER_LEAVING_WORLD",
    "PLAYER_REGEN_DISABLED", "PLAYER_REGEN_ENABLED", "PLAYER_DEAD",
    "LOOT_READY", "LOOT_OPENED", "LOOT_CLOSED"}) do
    owner:RegisterEvent(event)
end
owner:RegisterUnitEvent("UNIT_SPELLCAST_CHANNEL_START", "player")
owner:RegisterUnitEvent("UNIT_SPELLCAST_CHANNEL_STOP", "player")
owner:SetScript("OnEvent", function(_, event, unit, castGUID, spellID)
    if event == "PLAYER_LOGIN" or (event == "PLAYER_REGEN_ENABLED" and cleanupPending) then
        if not InCombatLockdown() then restore() end
        return
    end
    if not active then return end
    if event == "PLAYER_LOGOUT" or event == "PLAYER_LEAVING_WORLD"
        or event == "PLAYER_REGEN_DISABLED" or event == "PLAYER_DEAD" then
        stop(text.stopped)
    elseif event == "UNIT_SPELLCAST_CHANNEL_START" and not issecretvalue(spellID) and fishingSpells[spellID] then
        if not lineOut then
            casts = casts + 1
            castLabel:SetFormattedText(text.casts, casts)
        end
        lineOut = true
        lastLineAt = GetTime()
        lastActivity = lastLineAt
        paint(CHANNEL)
    elseif event == "UNIT_SPELLCAST_CHANNEL_STOP" and lineOut then
        lineOut = false
        lastLineAt = GetTime()
        readyAt = math.max(readyAt, lastLineAt + 1.35)
        if state ~= LOOT then paint(WAIT) end
    elseif (event == "LOOT_READY" or event == "LOOT_OPENED") and (lineOut or GetTime() - lastLineAt < 2) then
        lootOpen = true
        paint(LOOT)
    elseif event == "LOOT_CLOSED" and lootOpen then
        lootOpen = false
        readyAt = GetTime() + 1.35
    end
end)
