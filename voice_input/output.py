"""文字上屏：剪贴板 + Ctrl+V 粘贴（比逐字模拟快且不丢字）"""
import logging
import threading
import time

import keyboard
import pyperclip

logger = logging.getLogger(__name__)


def type_text(text: str, restore_delay: float = 0.4):
    """把文字粘贴到当前窗口，随后恢复原剪贴板内容"""
    old = None
    try:
        old = pyperclip.paste()
    except Exception:
        logger.debug("读取剪贴板失败", exc_info=True)

    pyperclip.copy(text)
    keyboard.send("ctrl+v")

    if old is not None:
        def restore():
            time.sleep(restore_delay)
            try:
                # 仅当剪贴板仍是本次内容时才恢复，避免覆盖用户的新复制
                if pyperclip.paste() == text:
                    pyperclip.copy(old)
            except Exception:
                logger.debug("恢复剪贴板失败", exc_info=True)

        threading.Thread(target=restore, daemon=True).start()
