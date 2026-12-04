"""配置管理：config.json + 命令行覆盖"""
import dataclasses
import json
import os
from dataclasses import dataclass, field


@dataclass
class Config:
    # ---- 识别 ----
    model_size: str = "medium"       # tiny / base / small / medium / large-v3
    device: str = "cuda"             # cuda / cpu
    compute_type: str = "float16"    # GPU: float16；CPU: int8
    language: str = "zh"             # zh / en / 留空则自动检测
    initial_prompt: str = "以下是普通话句子，请使用简体中文，标点符号使用逗号和句号。"

    # ---- 操作 ----
    hotkeys: list = field(default_factory=lambda: ["f9", "right ctrl"])  # 按住说话
    quit_key: str = "ctrl+alt+q"     # 退出程序

    # ---- 录音 ----
    sample_rate: int = 16000
    min_record_sec: float = 0.4      # 更短的按键视为误触

    # ---- 上屏 ----
    paste_restore_delay: float = 0.4  # 粘贴后恢复剪贴板的延迟（秒）

    @classmethod
    def from_dict(cls, data: dict) -> "Config":
        known = {f.name for f in dataclasses.fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})


def load_config(path: str = None) -> Config:
    """从 JSON 文件加载配置；文件不存在则返回默认配置"""
    if path and os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            return Config.from_dict(json.load(f))
    return Config()
