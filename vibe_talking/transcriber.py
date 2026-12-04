"""faster-whisper 识别封装"""
import logging

import numpy as np
from faster_whisper import WhisperModel

from .config import Config
from .text import normalize_text

logger = logging.getLogger(__name__)


class Transcriber:
    def __init__(self, cfg: Config):
        logger.info("正在加载模型 %s (%s, %s) ...",
                    cfg.model_size, cfg.device, cfg.compute_type)
        self.cfg = cfg
        self.model = WhisperModel(
            cfg.model_size, device=cfg.device, compute_type=cfg.compute_type)
        logger.info("模型加载完成")

    def transcribe(self, audio: np.ndarray) -> str:
        """识别 float32 波形，返回规范化文本（过短返回空串）"""
        if audio.size < self.cfg.sample_rate * self.cfg.min_record_sec:
            return ""
        segments, info = self.model.transcribe(
            audio,
            language=self.cfg.language or None,
            vad_filter=True,
            beam_size=5,
            initial_prompt=self.cfg.initial_prompt if self.cfg.language == "zh" else None,
            condition_on_previous_text=False,
        )
        text = "".join(s.text for s in segments)
        return normalize_text(text)
