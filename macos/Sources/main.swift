import AppKit
import ApplicationServices
import AVFoundation
import Metal

@MainActor
final class DictationApp: NSObject, NSApplicationDelegate {
    private struct Capture {
        let key: DictationKey
        let target: InputTarget
        let directory: URL
        let recorder: AVAudioRecorder
    }

    private let statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.squareLength)
    private let status = NSMenuItem(title: "正在启动…", action: nil, keyEquivalent: "")
    private let modelItem = NSMenuItem(title: "正在检测 GPU…", action: nil, keyEquivalent: "")
    private var tap: CFMachPort?
    private var capture: Capture?
    private var whisper: Whisper?
    private var preparing = false
    private var busy = false
    private var language = UserDefaults.standard.string(forKey: "language") ?? "zh"
    private var languageItems: [NSMenuItem] = []

    func applicationDidFinishLaunching(_ notification: Notification) {
        statusItem.button?.image = NSImage(systemSymbolName: "waveform", accessibilityDescription: "vibe-talking")
        statusItem.button?.toolTip = "vibe-talking"
        let menu = NSMenu()
        menu.addItem(status)
        menu.addItem(modelItem)
        menu.addItem(.separator())
        menu.addItem(item("授权麦克风", #selector(requestMicrophone)))
        menu.addItem(item("授权输入监控", #selector(requestKeyboard)))
        menu.addItem(item("授权辅助功能", #selector(requestAccessibility)))
        menu.addItem(item("重新检查", #selector(refresh)))
        let languageMenu = NSMenu()
        for (title, code) in [("普通话", "zh"), ("English", "en"), ("自动检测", "auto")] {
            let option = item(title, #selector(changeLanguage(_:)))
            option.representedObject = code
            languageItems.append(option)
            languageMenu.addItem(option)
        }
        let submenu = NSMenuItem(title: "识别语言", action: nil, keyEquivalent: "")
        menu.addItem(submenu)
        menu.setSubmenu(languageMenu, for: submenu)
        updateLanguageMenu()
        menu.addItem(.separator())
        menu.addItem(item("退出 vibe-talking", #selector(quit)))
        statusItem.menu = menu
        refresh()
    }

    func applicationWillTerminate(_ notification: Notification) {
        cancelRecording()
        if let tap { CFMachPortInvalidate(tap) }
    }

    private func item(_ title: String, _ action: Selector) -> NSMenuItem {
        let item = NSMenuItem(title: title, action: action, keyEquivalent: "")
        item.target = self
        return item
    }

    @objc private func quit() { NSApp.terminate(nil) }

    @objc private func changeLanguage(_ sender: NSMenuItem) {
        guard let code = sender.representedObject as? String else { return }
        language = code
        UserDefaults.standard.set(code, forKey: "language")
        updateLanguageMenu()
    }

    private func updateLanguageMenu() {
        for item in languageItems { item.state = (item.representedObject as? String) == language ? .on : .off }
    }

    @objc private func requestMicrophone() {
        Task {
            if await AVCaptureDevice.requestAccess(for: .audio) {
                refresh()
            } else {
                openSettings("Privacy_Microphone")
            }
        }
    }

    @objc private func requestKeyboard() {
        if CGPreflightListenEventAccess() || CGRequestListenEventAccess() {
            refresh()
        } else {
            openSettings("Privacy_ListenEvent")
        }
    }

    @objc private func requestAccessibility() {
        let options = ["AXTrustedCheckOptionPrompt": true] as CFDictionary
        if AXIsProcessTrustedWithOptions(options) { refresh() }
    }

    private func openSettings(_ pane: String) {
        if let url = URL(string: "x-apple.systempreferences:com.apple.preference.security?\(pane)") {
            NSWorkspace.shared.open(url)
        }
    }

    @objc private func refresh() {
        guard !busy, capture == nil, !preparing else { return }
        if tap == nil, CGPreflightListenEventAccess() { installKeyboardTap() }
        if whisper != nil { updateStatus(); return }
        guard let gpu = MTLCreateSystemDefaultDevice() else {
            status.title = "未检测到 Metal GPU"
            return
        }
        guard let engine = Bundle.main.executableURL?.deletingLastPathComponent()
            .appendingPathComponent("whisper-cli"), FileManager.default.isExecutableFile(atPath: engine.path) else {
            status.title = "找不到 whisper-cli，请重新安装应用"
            return
        }
        let choice = WhisperModel.choose(memory: UInt64(gpu.recommendedMaxWorkingSetSize))
        modelItem.title = "\(gpu.name) · \(choice.name)"
        preparing = true
        status.title = "正在检查模型缓存…"
        Task {
            defer { preparing = false }
            do {
                let cache = try FileManager.default.url(for: .applicationSupportDirectory, in: .userDomainMask,
                                                        appropriateFor: nil, create: true)
                    .appendingPathComponent("vibe-talking", isDirectory: true)
                    .appendingPathComponent("ModelCache", isDirectory: true)
                let model = try await Task.detached(priority: .userInitiated) { [weak self] in
                    try await choice.prepare(in: cache) { [weak self] in
                        await self?.showDownload(name: choice.name)
                    }
                }.value
                whisper = Whisper(executable: engine, model: model)
                updateStatus()
            } catch {
                status.title = error.localizedDescription
            }
        }
    }

    private func showDownload(name: String) { status.title = "正在下载模型 \(name)…" }

    private func updateStatus() {
        if AVCaptureDevice.authorizationStatus(for: .audio) != .authorized {
            status.title = "请授权麦克风，再点重新检查"
        } else if tap == nil {
            status.title = "请授权输入监控，再点重新检查"
        } else if !AXIsProcessTrusted() {
            status.title = "请授权辅助功能，再点重新检查"
        } else {
            status.title = "就绪 · 按住 F9 或右 Control 说话"
        }
    }

    private func installKeyboardTap() {
        let types: [CGEventType] = [.keyDown, .keyUp, .flagsChanged]
        let mask = types.reduce(CGEventMask(0)) { $0 | (CGEventMask(1) << $1.rawValue) }
        guard let port = CGEvent.tapCreate(tap: .cgSessionEventTap, place: .headInsertEventTap,
                                          options: .listenOnly, eventsOfInterest: mask, callback: { _, type, event, context in
            if let context {
                let app = Unmanaged<DictationApp>.fromOpaque(context).takeUnretainedValue()
                if type == .tapDisabledByTimeout || type == .tapDisabledByUserInput {
                    DispatchQueue.main.async { app.reenableKeyboardTap() }
                } else if let (key, pressed) = DictationKey.decode(type, event) {
                    DispatchQueue.main.async { app.handle(key, pressed: pressed) }
                }
            }
            return Unmanaged.passUnretained(event)
        }, userInfo: Unmanaged.passUnretained(self).toOpaque()),
        let source = CFMachPortCreateRunLoopSource(kCFAllocatorDefault, port, 0) else { return }
        tap = port
        CFRunLoopAddSource(CFRunLoopGetMain(), source, kCFRunLoopCommonModes)
        CGEvent.tapEnable(tap: port, enable: true)
    }

    private func reenableKeyboardTap() {
        cancelRecording()
        if let tap { CGEvent.tapEnable(tap: tap, enable: true) }
        if !busy, whisper != nil { updateStatus() }
    }

    private func handle(_ key: DictationKey, pressed: Bool) {
        if pressed {
            guard capture == nil, !busy, whisper != nil else { return }
            startRecording(key)
        } else if let capture, capture.key == key, let whisper {
            stopRecording(capture, whisper: whisper)
        }
    }

    private func startRecording(_ key: DictationKey) {
        guard AVCaptureDevice.authorizationStatus(for: .audio) == .authorized, AXIsProcessTrusted() else {
            updateStatus()
            return
        }
        guard let target = InputTarget.capture() else {
            status.title = "请先点进要输入的文本区"
            return
        }

        let directory = FileManager.default.temporaryDirectory.appendingPathComponent("vibe-talking-\(UUID())")
        do {
            try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: false,
                                                    attributes: [.posixPermissions: 0o700])
            let recorder = try AVAudioRecorder(url: directory.appendingPathComponent("speech.wav"), settings: [
                AVFormatIDKey: kAudioFormatLinearPCM, AVSampleRateKey: 16000, AVNumberOfChannelsKey: 1,
                AVLinearPCMBitDepthKey: 16, AVLinearPCMIsFloatKey: false, AVLinearPCMIsBigEndianKey: false,
            ])
            guard recorder.record() else { throw DictationError.message("无法开始录音，请检查麦克风。") }
            capture = Capture(key: key, target: target, directory: directory, recorder: recorder)
            status.title = "录音中…"
            play("Tink")
        } catch {
            try? FileManager.default.removeItem(at: directory)
            status.title = error.localizedDescription
            play("Basso")
        }
    }

    private func cancelRecording() {
        guard let capture else { return }
        self.capture = nil
        capture.recorder.stop()
        try? FileManager.default.removeItem(at: capture.directory)
    }

    private func stopRecording(_ capture: Capture, whisper: Whisper) {
        self.capture = nil
        let duration = capture.recorder.currentTime
        capture.recorder.stop()
        guard duration >= 0.4 else {
            try? FileManager.default.removeItem(at: capture.directory)
            status.title = "录音太短，按住热键说完再松开"
            play("Basso")
            return
        }

        busy = true
        status.title = "识别中…"
        let url = capture.recorder.url
        let language = self.language
        Task {
            defer {
                busy = false
                try? FileManager.default.removeItem(at: capture.directory)
            }
            do {
                let text = try await Task.detached(priority: .userInitiated) {
                    try whisper.transcribe(url, language: language)
                }.value
                if text.isEmpty {
                    status.title = "没有识别到语音"
                    play("Basso")
                } else if await capture.target.paste(text) {
                    status.title = "已发送粘贴 · \(text.count) 字符"
                    play("Pop")
                } else {
                    status.title = "焦点或剪贴板已变化，已跳过粘贴"
                    play("Basso")
                }
            } catch {
                status.title = error.localizedDescription
                play("Basso")
            }
        }
    }

    private func play(_ name: String) {
        if let sound = NSSound(named: NSSound.Name(name)) { sound.play() } else { NSSound.beep() }
    }
}

@main
struct VibeTalking {
    @MainActor static func main() {
        let app = NSApplication.shared
        let delegate = DictationApp()
        app.delegate = delegate
        app.setActivationPolicy(.accessory)
        withExtendedLifetime(delegate) { app.run() }
    }
}
