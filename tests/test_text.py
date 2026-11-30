from voice_input.text import normalize_text


def test_normalize_odd_punctuation():
    assert normalize_text("你好﹑世界") == "你好，世界"
    assert normalize_text("真的吗﹖") == "真的吗？"
    assert normalize_text("太好了﹗") == "太好了！"


def test_normalize_common_punctuation_unchanged():
    assert normalize_text("你好，世界！") == "你好，世界"


def test_strip_edge_punct():
    assert normalize_text("，你好。") == "你好"
    assert normalize_text("  你好  ") == "你好"
