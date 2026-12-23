"""faster-whisper 识别封装"""
import logging

import numpy as np
from faster_whisper import WhisperModel

from .config import Config
from .gpu import select_gpu
from .model_cache import resolve_model
from .text import normalize_text

logger = logging.getLogger(__name__)


class Transcriber:
    def __init__(self, cfg: Config):
        if cfg.device != "cuda":
            raise ValueError('试用版需要 NVIDIA GPU，请将 config.json 的 device 设为 "cuda"。')
        gpu, model_size, compute_type = select_gpu(cfg.model_size, cfg.compute_type)
        logger.info("已选择 %s（CUDA %d，%d MiB 显存）和模型 %s（%s）",
                    gpu.name, gpu.index, gpu.memory_mib, model_size, compute_type)
        model_path = resolve_model(model_size)
        logger.info("正在加载模型 %s。", model_size)
        self.cfg = cfg
        self.model = WhisperModel(
            str(model_path), device="cuda", device_index=gpu.index, compute_type=compute_type,
            local_files_only=True)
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
        result = normalize_text(text)
        if not self.cfg.punctuation:
            result = result.translate(str.maketrans("", "", "，。？！；：、,.!?;:"))
        return result
