# wow_auto_fish

English · [简体中文](README.zh-CN.md)

This project automates fishing in World of Warcraft Retail. The AutoFishing addon displays a color marker in the upper-left corner of the game window. A desktop helper reads the marker and listens for the bobber splash to cast, reel in, loot, and cast again. It sends keystrokes only when the game is in the foreground and the marker shows the expected state.

> **Account risk**
>
> Unauthorized gameplay automation may lead to account penalties. Review the [Blizzard End User License Agreement](https://www.blizzard.com/en-us/legal/bfbbb648-bcc6-4b78-a5c7-e2fe20c135df/blizzard-end-user-license-agreement) before use.

## Choose a portable package

Download the ZIP for your platform from the table below and **extract the entire archive**. Each package includes the addon, CPython 3.13, and the audio dependencies. No separate Python installation or developer tools are needed to run it. If you downloaded GitHub's source archive, [build a portable package](#build-from-source) first.

| Game client | Package | Start helper | Stop helper |
| --- | --- | --- | --- |
| Native Windows 10 or 11, x64 | [AutoFishing-Windows-x64.zip](https://github.com/52atlidong/wow_auto_fish/releases/latest/download/AutoFishing-Windows-x64.zip) | `Start.cmd` | `Stop.cmd` |
| CrossOver on Apple Silicon, macOS 14 or later | [AutoFishing-macOS-arm64.zip](https://github.com/52atlidong/wow_auto_fish/releases/latest/download/AutoFishing-macOS-arm64.zip) | `Start.command` | `Stop.command` |

In-game messages and the cast counter follow the WoW client language. Simplified and Traditional Chinese clients use their respective Chinese text. All other clients use English. The desktop helper's terminal messages are in Chinese.

## Start fishing

1. Log in with a character who knows Fishing. Stand near the water, face it, and keep the game window visible.
2. Double-click the start script for your platform. On Windows, the helper locates the addon folder using the running `_retail_\Wow.exe` process. On macOS, it searches CrossOver bottles. If you see `插件已更新` (addon updated), enter `/reload` in game. If the addon still does not appear, restart the game.
3. Enter **`/afish`** in game chat and return focus to the game. The helper spends about six seconds learning three splash sounds, then starts fishing. Keep the game in the foreground.
4. Check the `Casts: N` counter beside the marker. It resets at the start of each session and increments when Fishing begins channeling. Canceling a cast after that point still counts. Failed keypress attempts do not count. The terminal tracks loot separately.

## Stop fishing

Enter **`/afish`** again to stop the addon and restore settings. The addon also stops on combat, death, leaving the world, or 90 seconds without fishing activity.

To exit the desktop helper, double-click the stop script, close the terminal window, or press Ctrl+C. You can also run `.\Start.cmd --stop` on Windows or `./Start.command --stop` on macOS. This stops keystrokes immediately. If the addon is still active, enter `/afish` to restore settings immediately or wait for the inactivity timeout.

| Temporary key | Action |
| --- | --- |
| F6 | Cast Fishing |
| F7 | Interact with the bobber to reel in |
| F8 | Play calibration sounds |

The helper sends these keys automatically. The addon temporarily changes auto-loot, interaction, and sound settings. If combat prevents key bindings from being restored, the addon restores them after combat ends.

## Permissions and audio

- **Windows** — Run the game and helper as a regular user. Installing or updating the addon requires write access to `_retail_\Interface\AddOns`. Different privilege levels can prevent keystrokes from reaching the game.
- **macOS** — When prompted, grant Screen & System Audio Recording and Accessibility access in System Settings → Privacy & Security, then reopen the launcher.
- **Both platforms** — Audio processing runs locally. No microphone access is required.

On Windows build 20348 and later, the helper captures game process audio. Earlier Windows 10 builds use the default playback device's mixed output. In that mode, route WoW audio to the default device and pause other audio or move it to another device. The terminal shows the active mode. See Microsoft's guides to [process loopback](https://learn.microsoft.com/en-us/windows/win32/api/audioclientactivationparams/ns-audioclientactivationparams-audioclient_process_loopback_params) and [device loopback](https://learn.microsoft.com/en-us/windows/win32/coreaudio/loopback-recording).

## Troubleshooting

- **Game window missing** — Make sure you are logged in to Retail and the window is visible. For multiple installations, set `WOW_RETAIL` to the full path of the desired `_retail_` directory.
- **Marker visible but no casts** — Focus the game, close chat and the game menu, then press F6 to check whether you can fish at that spot.
- **Calibration failed** — Check that you can hear all three splashes, choose a quieter spot, and restart.
- **No loot** — Check your bag space and look for other interactable objects near the bobber.
- **Diagnostics** — Run the start script with `--check` to check the client and basic runtime conditions.

## Build from source

Run the appropriate command from the repository root with Python 3. The first build downloads dependencies. The build script verifies SHA-256 checksums against `tools/runtime-lock.json`, caches downloads in `.build/vendor/`, and writes ZIP files to `dist/`.

| Target | Command |
| --- | --- |
| Windows x64 | `python3 tools/build_portable.py windows` |
| macOS arm64 | `python3 tools/build_portable.py macos` |
| Both | `python3 tools/build_portable.py windows macos` |

On Windows, you can use `py -3` in place of `python3`. Building the macOS package requires an Apple Silicon Mac with Xcode Command Line Tools.

From the extracted package directory, run `.\Start.cmd --self-test` on Windows or `./Start.command --self-test` on macOS. This replays a test session offline without sending keystrokes. For development, run `Tests/test_fishing.py` with the bundled Python interpreter and `Tests/addon_counter.lua` with Lua 5.1 from the repository root.

## Editing translations

Edit in-game messages in `AutoFishing/Locales.lua`. Use the same keys and format placeholders in `enUS`, `zhCN`, and `zhTW`. Missing translations fall back to English. The addon list description lives in the `Notes` fields of `AutoFishing/AutoFishing.toc`, which loads the translations before `AutoFishing.lua`.
