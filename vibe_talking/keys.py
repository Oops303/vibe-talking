"""热键与键盘事件的精确匹配

修复 keyboard 库的已知问题：左右 Ctrl/Shift/Alt 的扫描码相同
（Windows 仅靠 is_extended 标志区分，而 keyboard 的事件不保留该标志），
按名字匹配时会把左键事件也当作右键触发。
事件的 name 是唯一可靠依据（可能是英文或本地化名称，如 "right ctrl" / "右 Ctrl"）。
"""

_SIDE_MARKERS = {
    "right": ("right", "右"),
    "left": ("left", "左"),
}

# 按键基名的多语言同义词（键名本体可能是本地化名称）
_BASE_SYNONYMS = {
    "ctrl": ("ctrl", "control", "strg", "控制"),
    "alt": ("alt", "menu", "替换", "选单"),
    "shift": ("shift", "上档", "移位"),
}


def match_hotkey(hotkey: str, event_name) -> bool:
    """判断键盘事件是否属于指定热键（用于收紧 keyboard 库的宽松匹配）"""
    if not event_name:
        return False
    name = str(event_name).lower().replace(" ", "")
    hk = str(hotkey).lower().replace(" ", "")
    if hk and name == hk:
        return True

    side = ""
    for s in ("right", "left"):
        if hk.startswith(s):
            side = s
            hk = hk[len(s):]
            break

    aliases = _BASE_SYNONYMS.get(hk, (hk,))
    if side and hk:
        return any(name == marker + alias for marker in _SIDE_MARKERS[side] for alias in aliases)
    if hk in _BASE_SYNONYMS:
        return any(name == marker + alias for marker in ("", "left", "right", "左", "右")
                   for alias in aliases)
    return False
