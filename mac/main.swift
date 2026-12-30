import AppKit
import ApplicationServices
import CoreMedia
import ScreenCaptureKit

func say(_ message: String) { FileHandle.standardError.write(Data((message + "\n").utf8)) }

enum FishingKey: UInt16 { case cast = 97, interact = 98, sample = 100 }

// stdout is reserved for [tag: UInt8][length: UInt32 LE][payload] packets.
func packet(_ tag: UInt8, _ payload: Data) {
    var size = UInt32(payload.count).littleEndian
    var frame = Data([tag])
    withUnsafeBytes(of: &size) { frame.append(contentsOf: $0) }
    frame.append(payload)
    FileHandle.standardOutput.write(frame)
}

func die(_ message: String) -> Never {
    FileHandle.standardError.write(Data((message + "\n").utf8))
    exit(1)
}

func wowProcess(_ name: String) -> Bool {
    ["wow.exe", "world of warcraft"].contains(name.lowercased())
}

final class Capture: NSObject, SCStreamOutput, SCStreamDelegate {
    let pid: pid_t
    let gameAccessibility: AXUIElement
    let queue = DispatchQueue(label: "AutoFishing.Capture")
    var stream: SCStream?
    var processMonitor: DispatchSourceProcess?
    var stopSignal: DispatchSourceSignal?
    var lastVideo = -Double.infinity
    var visibleState: Int?
    var previouslyFrontmost: Bool?

    func isGameFrontmost() -> Bool {
        // Query the game itself. Workspace activation notifications can be stale
        // on the ScreenCaptureKit callback queue of this command-line process.
        var value: CFTypeRef?
        let status = AXUIElementCopyAttributeValue(gameAccessibility, kAXFrontmostAttribute as CFString, &value)
        return status == .success && (value as? Bool) == true
    }

    func observe(_ state: Int?) {
        visibleState = state
        packet(1, Data([UInt8(state ?? 0)]))
    }

    func listen() {
        FileHandle.standardInput.readabilityHandler = { [weak self] file in
            let commands = file.availableData
            if commands.isEmpty { exit(0) }
            guard let self else { return }
            self.queue.async {
                for command in commands where ProcessInfo.processInfo.systemUptime - self.lastVideo < 1 {
                    switch (self.visibleState, command) {
                    case (1, 6): _ = self.press(.cast)
                    case (2, 7): _ = self.press(.interact)
                    case (1, 8): _ = self.press(.sample)
                    default: break
                    }
                }
            }
        }
    }

    init(pid: pid_t) {
        self.pid = pid
        self.gameAccessibility = AXUIElementCreateApplication(pid)
        super.init()
        AXUIElementSetMessagingTimeout(gameAccessibility, 0.2)
    }

    func press(_ key: FishingKey) -> Bool {
        guard isGameFrontmost(),
              let down = CGEvent(keyboardEventSource: nil, virtualKey: key.rawValue, keyDown: true),
              let up = CGEvent(keyboardEventSource: nil, virtualKey: key.rawValue, keyDown: false)
        else { return false }
        down.flags = []
        up.flags = []
        // CrossOver's game input reads the foreground HID event stream.
        down.post(tap: .cghidEventTap)
        Thread.sleep(forTimeInterval: 0.045)
        up.post(tap: .cghidEventTap)
        return true
    }

    func stream(_ stream: SCStream, didStopWithError error: Error) {
        die("游戏窗口采集已停止：\(error.localizedDescription)")
    }

    func stream(_ stream: SCStream, didOutputSampleBuffer sample: CMSampleBuffer, of type: SCStreamOutputType) {
        let now = ProcessInfo.processInfo.systemUptime
        if type == .screen {
            guard let attachments = CMSampleBufferGetSampleAttachmentsArray(sample, createIfNecessary: false)
                    as? [[SCStreamFrameInfo: Any]],
                  let raw = attachments.first?[.status] as? Int,
                  let status = SCFrameStatus(rawValue: raw) else { return }
            let frontmost = isGameFrontmost()
            if previouslyFrontmost != frontmost {
                say(frontmost ? "魔兽已在前台，等待读取钓鱼色标。" : "魔兽在后台或焦点不可用，已暂停按键。")
                previouslyFrontmost = frontmost
            }
            guard frontmost else {
                observe(nil)
                return
            }
            if status == .idle {
                lastVideo = now
                observe(visibleState)
                return
            }
            guard status == .complete, let image = sample.imageBuffer else {
                observe(nil)
                return
            }
            lastVideo = now
            guard CVPixelBufferLockBaseAddress(image, .readOnly) == kCVReturnSuccess else { return }
            defer { CVPixelBufferUnlockBaseAddress(image, .readOnly) }
            guard let base = CVPixelBufferGetBaseAddress(image) else { return }
            let state = markerState(bytes: base.assumingMemoryBound(to: UInt8.self),
                                    width: CVPixelBufferGetWidth(image), height: CVPixelBufferGetHeight(image),
                                    stride: CVPixelBufferGetBytesPerRow(image))
            observe(state)
        } else if type == .audio, visibleState != nil, now - lastVideo < 1 {
            guard let description = sample.formatDescription,
                  let info = CMAudioFormatDescriptionGetStreamBasicDescription(description)?.pointee,
                  info.mFormatID == kAudioFormatLinearPCM, info.mFormatFlags & kAudioFormatFlagIsFloat != 0,
                  info.mChannelsPerFrame == 1, info.mBitsPerChannel == 32, info.mSampleRate == 48000 else {
                die("系统返回的游戏音频格式不受支持，需要 48 kHz 单声道浮点 PCM。")
            }
            do {
                try sample.withAudioBufferList { buffers, _ in
                    guard let buffer = buffers.first, let data = buffer.mData else { return }
                    packet(2, Data(bytes: data, count: Int(buffer.mDataByteSize)))
                }
            } catch { die("读取游戏声音失败：\(error.localizedDescription)") }
        }
    }
}

func gameWindows() -> [[String: Any]] {
    let windows = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID)
    return (windows as? [[String: Any]] ?? []).filter { wowProcess($0[kCGWindowOwnerName as String] as? String ?? "") }
}

func run() async throws -> Capture {
    let content = try await SCShareableContent.excludingDesktopWindows(true, onScreenWindowsOnly: true)
    let pids = gameWindows().compactMap { $0[kCGWindowOwnerPID as String] as? pid_t }
    let windows = content.windows.filter { window in
        guard let owner = window.owningApplication else { return false }
        return (wowProcess(owner.applicationName) || pids.contains(owner.processID))
            && window.windowLayer == 0 && window.frame.width >= 320
    }
    guard let game = windows.max(by: { $0.frame.width * $0.frame.height < $1.frame.width * $1.frame.height }),
          let app = game.owningApplication,
          let display = content.displays.max(by: {
              let a = $0.frame.intersection(game.frame), b = $1.frame.intersection(game.frame)
              return a.width * a.height < b.width * b.height
          }), display.frame.intersects(game.frame) else { die("未找到可见的魔兽正式服窗口，请先打开客户端。") }
    let capture = Capture(pid: app.processID)
    // Finish any pending key-up on the capture queue before closing the pipe.
    signal(SIGTERM, SIG_IGN)
    let stopSignal = DispatchSource.makeSignalSource(signal: SIGTERM, queue: capture.queue)
    stopSignal.setEventHandler { exit(0) }
    capture.stopSignal = stopSignal
    stopSignal.resume()
    let monitor = DispatchSource.makeProcessSource(identifier: app.processID, eventMask: .exit, queue: capture.queue)
    monitor.setEventHandler { say("魔兽客户端已退出，钓鱼助手已关闭。"); exit(0) }
    capture.processMonitor = monitor
    monitor.resume()
    let filter = SCContentFilter(display: display, including: [app], exceptingWindows: [])
    let config = SCStreamConfiguration()
    config.width = 640
    config.height = max(2, Int(640 * display.frame.height / display.frame.width) / 2 * 2)
    config.minimumFrameInterval = CMTime(value: 1, timescale: 12)
    config.queueDepth = 3
    config.showsCursor = false
    config.pixelFormat = kCVPixelFormatType_32BGRA
    config.colorSpaceName = CGColorSpace.sRGB
    config.capturesAudio = true
    config.sampleRate = 48000
    config.channelCount = 1
    let stream = SCStream(filter: filter, configuration: config, delegate: capture)
    capture.stream = stream
    capture.listen()
    try stream.addStreamOutput(capture, type: .screen, sampleHandlerQueue: capture.queue)
    try stream.addStreamOutput(capture, type: .audio, sampleHandlerQueue: capture.queue)
    try await stream.startCapture()
    say("已连接 \(app.applicationName)。请在游戏里站到水边，输入 /afish 开始。再次输入可停止。")
    return capture
}

let checkOnly = CommandLine.arguments.dropFirst() == ["--check"]
let screenAllowed = CGPreflightScreenCaptureAccess()
let inputAllowed = CGPreflightPostEventAccess() && AXIsProcessTrusted()
if checkOnly {
    say("魔兽窗口 \(gameWindows().isEmpty ? "未发现" : "已发现")；屏幕与系统音频 \(screenAllowed ? "已授权" : "待授权")；模拟按键 \(inputAllowed ? "已授权" : "待授权")。")
    exit(screenAllowed && inputAllowed && !gameWindows().isEmpty ? 0 : 1)
}
guard CommandLine.arguments.dropFirst() == ["--bridge"] else { die("请通过 Start.command 运行。") }
let lockPath = (NSTemporaryDirectory() as NSString).appendingPathComponent("AutoFishing.lock")
let lockFD = open(lockPath, O_CREAT | O_RDWR | O_NOFOLLOW, 0o600)
guard lockFD >= 0, flock(lockFD, LOCK_EX | LOCK_NB) == 0 else { die("已有钓鱼助手运行，或无法锁定当前会话。") }
if !screenAllowed || !inputAllowed {
    if !screenAllowed { _ = CGRequestScreenCaptureAccess() }
    if !inputAllowed { _ = CGRequestPostEventAccess() }
    guard CGPreflightScreenCaptureAccess(), CGPreflightPostEventAccess(), AXIsProcessTrusted() else {
        die("请在「系统设置 → 隐私与安全性」为启动此程序的终端或系统提示的程序开启「屏幕与系统音频录制」和「辅助功能」，然后退出并重新打开它。")
    }
}
var liveCapture: Capture?
Task { @MainActor in
    do { liveCapture = try await run() }
    catch { die("无法开始采集：\(error.localizedDescription)") }
}
RunLoop.main.run()
