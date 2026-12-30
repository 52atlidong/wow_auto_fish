local _, addon = ...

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

local translation = messages[GetLocale()]
if translation and translation ~= messages.enUS then
    setmetatable(translation, {__index = messages.enUS})
end
addon.text = translation or messages.enUS
