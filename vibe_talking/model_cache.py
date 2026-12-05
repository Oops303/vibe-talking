"""Resolve Whisper models in the project or portable application's cache."""
import logging
import os
from pathlib import Path
import sys

from faster_whisper.utils import download_model
from huggingface_hub.errors import LocalEntryNotFoundError

logger = logging.getLogger(__name__)


def cache_directory() -> Path:
    if sys.platform.startswith("linux"):
        user_cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
        return user_cache / "vibe-talking" / "models"
    if getattr(sys, "frozen", False):
        root = Path(sys.executable).resolve().parent
        # Share the checkout's cache when running the executable built into dist/.
        checkout = root.parent.parent
        if (root.parent.name == "dist" and (checkout / "pyproject.toml").is_file()
                and (checkout / "vibe_talking" / "model_cache.py").is_file()):
            root = checkout
    else:
        root = Path(__file__).resolve().parents[1]
    return root / ".cache" / "trial-verification" / "hub"


def _nonempty(file: Path) -> bool:
    return file.is_file() and file.stat().st_size > 0


def _complete_model(directory: Path) -> bool:
    return (all(_nonempty(directory / name) for name in ("config.json", "model.bin", "tokenizer.json"))
            and any(_nonempty(file) for file in directory.glob("vocabulary.*")))


def resolve_model(model: str) -> Path:
    local_model = Path(model)
    if local_model.is_dir():
        if not _complete_model(local_model):
            raise RuntimeError(f"指定的本地模型文件不完整：{local_model.resolve()}")
        return local_model.resolve()

    cache = cache_directory()
    try:
        cached = Path(download_model(model, local_files_only=True, cache_dir=str(cache)))
    except LocalEntryNotFoundError:
        cached = None

    if cached is not None and _complete_model(cached):
        logger.info("使用已缓存的模型：%s", cached)
        return cached

    logger.info("正在将模型 %s 下载到 %s，完成后可离线使用。", model, cache)
    downloaded = Path(download_model(model, cache_dir=str(cache)))
    if not _complete_model(downloaded):
        raise RuntimeError(f"下载后模型文件仍不完整：{downloaded}")
    return downloaded
