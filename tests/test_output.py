import keyboard
import pyperclip

from vibe_talking import output


def test_focus_change_after_copy_restores_clipboard_without_pasting(monkeypatch):
    focus = iter(((2, 3), (2, 4)))
    clipboard = ["previous"]
    sent = []
    monkeypatch.setattr(output, "focused_target", lambda: next(focus))
    monkeypatch.setattr(output, "clipboard_sequence", lambda: len(clipboard))
    monkeypatch.setattr(pyperclip, "paste", lambda: clipboard[-1])
    monkeypatch.setattr(pyperclip, "copy", clipboard.append)
    monkeypatch.setattr(keyboard, "send", sent.append)

    assert not output.type_text("dictated", (2, 3), restore_delay=0)
    assert sent == []
    assert clipboard == ["previous", "dictated", "previous"]


def test_user_clipboard_update_is_preserved(monkeypatch):
    clipboard = ["previous"]
    monkeypatch.setattr(output, "focused_target", lambda: (2, 3))
    monkeypatch.setattr(output, "clipboard_sequence", lambda: len(clipboard))
    monkeypatch.setattr(pyperclip, "paste", lambda: clipboard[-1])
    monkeypatch.setattr(pyperclip, "copy", clipboard.append)
    monkeypatch.setattr(keyboard, "send", lambda key: clipboard.append("user copy"))

    assert output.type_text("dictated", (2, 3), restore_delay=0)
    assert clipboard == ["previous", "dictated", "user copy"]
