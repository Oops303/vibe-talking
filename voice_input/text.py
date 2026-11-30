"""识别文本的后处理"""

# Whisper 偶发输出的生僻标点 → 常用中文标点
PUNCT_MAP = {
    "﹑": "，",   # ﹑ 小型顿号
    "﹐": "，",   # ﹐ 小型逗号
    "﹔": "；",   # ﹔ 小型分号
    "︰": "：",   # ︰ 小型冒号
    "﹖": "？",   # ﹖ 小型问号
    "﹗": "！",   # ﹗ 小型感叹号
}

_EDGE_PUNCT = "，。！？,.!? "


def normalize_text(text: str) -> str:
    """标点规范化并去除首尾残留标点"""
    for src, dst in PUNCT_MAP.items():
        text = text.replace(src, dst)
    return text.strip(_EDGE_PUNCT)
