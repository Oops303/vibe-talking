import AppKit
import ApplicationServices
import Carbon

enum DictationKey: UInt16 {
    case f9 = 101
    case rightControl = 62

    static func decode(_ type: CGEventType, _ event: CGEvent) -> (DictationKey, Bool)? {
        guard let key = DictationKey(rawValue: UInt16(truncatingIfNeeded:
            event.getIntegerValueField(.keyboardEventKeycode))) else { return nil }
        switch (key, type) {
        case (.f9, .keyDown):
            return event.getIntegerValueField(.keyboardEventAutorepeat) == 0 ? (key, true) : nil
        case (.f9, .keyUp):
            return (key, false)
        case (.rightControl, .flagsChanged):
            // Darwin's NX_DEVICERCTLKEYMASK identifies the right Ctrl independently of the left one.
            return (key, event.flags.rawValue & 0x2000 != 0)
        default:
            return nil
        }
    }
}

@MainActor
struct InputTarget {
    let pid: pid_t
    let field: AXUIElement

    static func capture() -> InputTarget? {
        guard let pid = NSWorkspace.shared.frontmostApplication?.processIdentifier,
              pid != ProcessInfo.processInfo.processIdentifier else { return nil }
        var element: CFTypeRef?
        guard AXUIElementCopyAttributeValue(AXUIElementCreateApplication(pid),
                                           kAXFocusedUIElementAttribute as CFString, &element) == .success,
              let element, CFGetTypeID(element) == AXUIElementGetTypeID() else { return nil }
        return InputTarget(pid: pid, field: element as! AXUIElement)
    }

    var stillFocused: Bool {
        guard let current = Self.capture() else { return false }
        return pid == current.pid && CFEqual(field, current.field)
    }

    func paste(_ text: String) async -> Bool {
        guard stillFocused,
              let down = CGEvent(keyboardEventSource: nil, virtualKey: CGKeyCode(kVK_ANSI_V), keyDown: true),
              let up = CGEvent(keyboardEventSource: nil, virtualKey: CGKeyCode(kVK_ANSI_V), keyDown: false)
        else { return false }

        let board = NSPasteboard.general
        let original = board.changeCount
        var saved: [NSPasteboardItem] = []
        for item in board.pasteboardItems ?? [] {
            let copy = NSPasteboardItem()
            for type in item.types {
                guard let bytes = item.data(forType: type), copy.setData(bytes, forType: type) else { return false }
            }
            saved.append(copy)
        }
        guard board.changeCount == original, stillFocused else { return false }
        board.clearContents()
        let wroteText = board.setString(text, forType: .string)
        let inserted = board.changeCount
        defer {
            if board.changeCount == inserted {
                board.clearContents()
                if !saved.isEmpty { _ = board.writeObjects(saved) }
            }
        }
        guard wroteText, stillFocused, board.changeCount == inserted else { return false }
        down.flags = .maskCommand
        up.flags = .maskCommand
        down.post(tap: .cghidEventTap)
        up.post(tap: .cghidEventTap)
        try? await Task.sleep(nanoseconds: 400_000_000)
        return true
    }
}
