# wow_auto_fish

[English](README.md) · 简体中文

这是一个用于魔兽世界正式服的自动钓鱼工具，包含 AutoFishing 插件和桌面助手。插件在游戏窗口左上角显示状态色标，助手根据色标和鱼漂声自动抛竿、收竿和拾取。只有游戏位于前台且色标状态匹配时，助手才会发送按键。

> **账号风险**　使用未经授权的软件自动控制角色可能导致账号受罚。使用前请阅读[暴雪最终用户许可协议](https://www.blizzard.com/en-us/legal/bfbbb648-bcc6-4b78-a5c7-e2fe20c135df/blizzard-end-user-license-agreement)。

## 选择便携包

点击下表中对应的压缩包下载并**完整解压**。两个包均内置 CPython 3.13、声音识别依赖和 AutoFishing 插件。首次启动及日常钓鱼均可离线加载这些组件。如果下载的是 GitHub 源码，请先按文末说明构建便携包。

| 客户端 | 压缩包 | 双击启动助手 | 双击关闭助手 |
| --- | --- | --- | --- |
| Windows 10 / 11 x64，原生魔兽世界正式服 | [AutoFishing-Windows-x64.zip](https://github.com/52atlidong/wow_auto_fish/releases/latest/download/AutoFishing-Windows-x64.zip) | `Start.cmd` | `Stop.cmd` |
| Apple Silicon Mac，macOS 14 或以上，CrossOver 正式服 | [AutoFishing-macOS-arm64.zip](https://github.com/52atlidong/wow_auto_fish/releases/latest/download/AutoFishing-macOS-arm64.zip) | `Start.command` | `Stop.command` |

游戏内提示和抛竿计数跟随客户端语言。简体和繁体中文客户端分别显示简体和繁体中文，其他客户端显示英文。桌面助手的终端提示仍为中文。

## 开始和停止

1. 登录已经学习钓鱼的角色，站到水边，面向水面。保持游戏窗口可见。
2. 启动助手。Windows 通过正在运行的 `_retail_\Wow.exe` 查找插件目录；Mac 在 CrossOver 容器中查找。看到「插件已更新」时在游戏里输入 `/reload`。如果新插件仍未出现在列表，退出游戏并重新登录。
3. 在游戏聊天框输入 **`/afish`**。左上角的色标旁会显示抛竿次数（简体中文为「已抛 N 杆」，繁体中文为「已拋 N 竿」，英文为 `Casts: N`）。每次启动从 0 开始，成功进入钓鱼引导时加 1。角色提前取消的已抛竿仍计数，未成功施放的按键重试不计。
4. 游戏保持前台。助手先用约 6 秒学习三种鱼漂声，然后自动抛竿、收竿、拾取和重抛。终端单独报告拾取次数。
5. 再次输入 **`/afish`** 停止并恢复设置。关闭助手窗口或按 Ctrl+C 可退出程序。进战、死亡、离开当前世界或 90 秒没有钓鱼活动也会停止插件。

要从游戏外关闭桌面助手，双击解压目录里的 **`Stop.command`**（Mac）或 **`Stop.cmd`**（Windows）。助手退出后会立即停止发送按键。如果游戏内插件仍然开启，它会在 90 秒无钓鱼活动后恢复设置。要立即恢复设置，可以在游戏中再输入一次 `/afish`。

从终端也可以关闭助手。macOS 使用 `./Start.command --stop`，Windows 使用 `.\Start.cmd --stop`。

| 临时按键 | 用途 |
| --- | --- |
| F6 | 施放钓鱼 |
| F7 | 与目标互动，收竿 |
| F8 | 播放鱼漂校准声 |

助手会自动发送这些按键。插件开启期间会临时调整自动拾取、交互距离和游戏声音设置；停止后会恢复，战斗锁定的按键在脱战后恢复。

## 权限

- **Windows**　游戏与助手均按普通用户运行即可。首次安装或更新插件，需要对 `_retail_\Interface\AddOns` 有写权限。如果进程权限等级不同，Windows 可能拦截模拟按键。助手在游戏处于前台时读取窗口左上角的色标，启动窗口会显示所用的音频模式。
- **macOS**　在「系统设置 → 隐私与安全性」按系统提示授权「屏幕与系统音频录制」和「辅助功能」，然后重新打开启动器。系统使用这两项权限读取游戏窗口、音频和发送按键。
- 两端均无需麦克风权限。识别在本地完成。包内依赖已经就绪，无须安装 Python、pip、Xcode 或 Visual Studio。

## 排查

- 窗口未找到时，确认客户端已登录正式服且可见。存在多份安装时，可用环境变量 `WOW_RETAIL` 指定目标 `_retail_` 目录。
- 有色标但不抛竿时，切回游戏，关闭聊天框和游戏菜单。按 F6 可检查角色是否能在当前位置钓鱼。
- 校准失败时，确认在游戏内可以听到三次水花声，选择安静的水域并重新启动。收竿后未拾取时，检查背包空间及浮标附近的其他可交互目标。
- 在终端给启动器追加 `--self-test` 可以使用自带 Python 运行离线回放，测试过程中不发送按键。`--check` 检查客户端及基本运行条件。
- Windows 内部版本 20348 及以上只采集魔兽进程音频。更早的 Windows 10 会自动使用兼容模式，识别默认播放设备上的混合声音。请让魔兽使用 Windows 默认的扬声器或耳机。后台音乐和视频也在该设备播放时可能影响识别，可以暂停播放，或将播放器设到另一台输出设备。[微软进程音频说明](https://learn.microsoft.com/en-us/windows/win32/api/audioclientactivationparams/ns-audioclientactivationparams-audioclient_process_loopback_params) · [播放设备回环说明](https://learn.microsoft.com/en-us/windows/win32/coreaudio/loopback-recording)

## 从源码构建

在仓库根目录用 Python 3 运行对应命令。首次构建需要联网下载依赖，脚本会按 `tools/runtime-lock.json` 校验 SHA-256，缓存到 `.build/vendor/`，并将压缩包写入 `dist/`。

| 构建目标 | 命令 |
| --- | --- |
| Windows x64 | `python3 tools/build_portable.py windows` |
| macOS arm64 | `python3 tools/build_portable.py macos` |
| 两个平台 | `python3 tools/build_portable.py windows macos` |

Windows 上可用 `py -3` 替代 `python3`。构建 macOS 包需要 Apple Silicon Mac 和 Xcode 命令行工具。

解压后，进入包目录运行 `.\Start.cmd --self-test`（Windows）或 `./Start.command --self-test`（macOS）。开发时也可以在仓库根目录用包内的 Python 运行 `Tests/test_fishing.py`，用 Lua 5.1 运行 `Tests/addon_counter.lua`。

## 维护翻译

游戏内文案集中在 `AutoFishing/Locales.lua`。修改时请保持 `enUS`、`zhCN` 和 `zhTW` 的键名和格式占位符一致，缺少翻译的条目会回退到英文。插件列表说明在 `AutoFishing/AutoFishing.toc` 的 `Notes` 字段中维护，该文件会先加载文案，再加载 `AutoFishing.lua`。
