from vibe_talking.text import normalize_text


def test_normalize_odd_punctuation():
    assert normalize_text("你好﹑世界") == "你好，世界"
    assert normalize_text("真的吗﹖") == "真的吗？"
    assert normalize_text("太好了﹗") == "太好了！"


def test_keep_sentence_punctuation():
    assert normalize_text("你好，世界！") == "你好，世界！"
    assert normalize_text("今天天气不错。") == "今天天气不错。"


def test_strip_fragment_punctuation():
    assert normalize_text("，你好。") == "你好。"      # 首部幻觉标点剥掉
    assert normalize_text("然后，") == "然后"          # 尾部未完句逗号剥掉
    assert normalize_text("  你好  ") == "你好"
