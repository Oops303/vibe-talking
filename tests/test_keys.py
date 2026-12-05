from vibe_talking.keys import match_hotkey


def test_right_ctrl_not_matched_by_left():
    """左 Ctrl 不能触发右 Ctrl 热键（本次修复的核心场景）"""
    for left_name in ("left ctrl", "左 Ctrl", "左Ctrl", "ctrl"):
        assert not match_hotkey("right ctrl", left_name), left_name


def test_right_ctrl_matched():
    for right_name in ("right ctrl", "右 Ctrl", "右Ctrl", "Right Control"):
        assert match_hotkey("right ctrl", right_name), right_name


def test_right_ctrl_not_matched_by_other_right_key():
    # 右 Shift / 右 Alt 不应触发右 Ctrl 热键
    assert not match_hotkey("right ctrl", "right shift")
    assert not match_hotkey("right ctrl", "right alt")


def test_plain_key():
    assert match_hotkey("f9", "f9")
    assert not match_hotkey("f9", "f10")
    assert not match_hotkey("f9", "left ctrl")
    assert not match_hotkey("f1", "f10")
    assert match_hotkey("right", "right")


def test_left_variant():
    assert match_hotkey("left alt", "left alt")
    assert match_hotkey("left alt", "左 Alt")
    assert not match_hotkey("left alt", "right alt")


def test_empty_or_none_name():
    assert not match_hotkey("right ctrl", None)
    assert not match_hotkey("right ctrl", "")
