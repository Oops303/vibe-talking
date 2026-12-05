"""仅在最初的输入目标仍有焦点时发送 Ctrl+V。"""
import ctypes
from ctypes import wintypes
import logging
import time

logger = logging.getLogger(__name__)


class GuiThreadInfo(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("active", wintypes.HWND),
        ("focus", wintypes.HWND),
        ("capture", wintypes.HWND),
        ("menu_owner", wintypes.HWND),
        ("move_size", wintypes.HWND),
        ("caret", wintypes.HWND),
        ("caret_rect", wintypes.RECT),
    ]


def focused_target():
    info = GuiThreadInfo()
    info.size = ctypes.sizeof(info)
    if ctypes.windll.user32.GetGUIThreadInfo(0, ctypes.byref(info)) and info.active:
        return info.active, info.focus
    return None


def clipboard_sequence():
    return ctypes.windll.user32.GetClipboardSequenceNumber()


def type_text(text: str, target, restore_delay: float = 0.4) -> bool:
    """发送粘贴快捷键，并在剪贴板内容仍属于本次操作时恢复原文。"""
    import keyboard
    import pyperclip

    if target is None or focused_target() != target:
        return False

    previous_sequence = clipboard_sequence()
    previous_text = pyperclip.paste()
    if clipboard_sequence() != previous_sequence:
        return False

    pyperclip.copy(text)
    paste_sequence = clipboard_sequence()
    try:
        if focused_target() != target or clipboard_sequence() != paste_sequence:
            return False
        keyboard.send("ctrl+v")
        time.sleep(restore_delay)
        return True
    finally:
        try:
            if clipboard_sequence() == paste_sequence and pyperclip.paste() == text:
                pyperclip.copy(previous_text)
        except Exception:
            logger.warning("恢复剪贴板失败")
