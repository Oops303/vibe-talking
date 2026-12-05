import ctranslate2
import pytest
from pathlib import Path

from vibe_talking import gpu, transcriber
from vibe_talking.config import Config


@pytest.mark.parametrize(("memory_mib", "model"), [
    (2048, "tiny"), (3072, "base"), (4096, "small"), (6144, "medium"),
    (8188, "large-v3-turbo"), (12288, "large-v3"),
])
def test_auto_model_by_vram(memory_mib, model):
    assert gpu.model_for_memory(memory_mib) == model


def test_uses_cuda_index_and_model_of_highest_memory_gpu(monkeypatch):
    monkeypatch.setattr(gpu, "cuda_devices", lambda: [
        gpu.CudaGpu(0, "smaller GPU", 4096), gpu.CudaGpu(1, "larger GPU", 8188),
    ])
    monkeypatch.setattr(gpu, "check_cuda_libraries", lambda: None)
    monkeypatch.setattr(ctranslate2, "get_supported_compute_types",
                        lambda device, index: {"int8_float16", "float32"})
    monkeypatch.setattr(transcriber, "resolve_model", lambda model: Path(model))
    calls = []
    monkeypatch.setattr(transcriber, "WhisperModel", lambda *args, **kwargs: calls.append((args, kwargs)))

    transcriber.Transcriber(Config())

    assert calls == [(('large-v3-turbo',), {
        "device": "cuda", "device_index": 1, "compute_type": "int8_float16", "local_files_only": True,
    })]


def test_unavailable_cuda_is_not_replaced_with_cpu(monkeypatch):
    def unavailable():
        raise RuntimeError("no CUDA GPU")

    monkeypatch.setattr(gpu, "cuda_devices", unavailable)
    with pytest.raises(RuntimeError, match="no CUDA GPU"):
        transcriber.Transcriber(Config())
    with pytest.raises(ValueError, match="NVIDIA GPU"):
        transcriber.Transcriber(Config(device="cpu"))
