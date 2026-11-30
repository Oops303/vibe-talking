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

# 首部的标点/空白视为幻觉残留，全部剥掉
_LEADING_JUNK = "，。！？,.!?、；：;: 　"
# 尾部只剥"句意未完"的标点和空白；。？！… 等句尾标点保留
_TRAILING_JUNK = "，,、；;：: 　"


def normalize_text(text: str) -> str:
    """标点规范化；剥掉首部幻觉标点与尾部未完句标点，保留句尾 。？！…”"""
    for src, dst in PUNCT_MAP.items():
        text = text.replace(src, dst)
    return text.lstrip(_LEADING_JUNK).rstrip(_TRAILING_JUNK)
