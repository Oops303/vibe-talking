"""Pinned snapshot downloads with resumable files and local discovery."""
import hashlib
import os
import re
import time
from pathlib import Path

import requests

from .model_cache import _complete_model

MODELS = {
    "tiny": ("75 MB", 2, "最快 · 基础精度"),
    "base": ("145 MB", 3, "很快 · 日常短句"),
    "small": ("485 MB", 4, "快速 · 均衡"),
    "medium": ("1.5 GB", 6, "较慢 · 高精度"),
    "large-v3-turbo": ("1.6 GB", 8, "快速 · 高精度"),
    "large-v3": ("3.1 GB", 12, "较慢 · 最高精度"),
}


def repository(name):
    owner = "mobiuslabsgmbh" if name == "large-v3-turbo" else "Systran"
    return f"{owner}/faster-whisper-{name}"


def local(root, name):
    direct = root / ("whisper-" + name)
    if _complete_model(direct):
        return direct
    snapshots = root / ("models--" + repository(name).replace("/", "--")) / "snapshots"
    return next((p for p in snapshots.glob("*") if _complete_model(p)), None)


def download(root: Path, name, cancel, report):
    base = os.getenv("HF_ENDPOINT", "https://huggingface.co").rstrip("/")
    repo = repository(name)
    response = requests.get(f"{base}/api/models/{repo}?blobs=true", timeout=25)
    response.raise_for_status()
    metadata = response.json()
    revision = metadata["sha"]
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("模型版本无效")
    files = {f["rfilename"]: f for f in metadata["siblings"]
             if f["rfilename"] in {"config.json", "tokenizer.json", "model.bin",
                                   "preprocessor_config.json", "vocabulary.txt", "vocabulary.json"}}
    total = sum(f["size"] for f in files.values())
    target = root / ("whisper-" + name)
    stage = root / f".{name}-{revision}"
    stage.mkdir(parents=True, exist_ok=True)
    done = received = 0
    start = last = time.monotonic()
    for filename, info in files.items():
        path = stage / filename
        size = info["size"]
        offset = path.stat().st_size if path.exists() else 0
        if cancel.is_set():
            raise InterruptedError()
        if offset < size:
            headers = {"Range": f"bytes={offset}-"} if offset else {}
            with requests.get(f"{base}/{repo}/resolve/{revision}/{filename}",
                              headers=headers, stream=True, timeout=30) as r:
                r.raise_for_status()
                if r.status_code != 206:
                    offset = 0
                with path.open("ab" if offset else "wb") as out:
                    for block in r.iter_content(256 * 1024):
                        if cancel.is_set():
                            raise InterruptedError()
                        received += out.write(block)
                        now = time.monotonic()
                        if now - last > .15:
                            report(int(100 * (done + out.tell()) / total),
                                   f"{received / (now-start) / 1e6:.1f} MB/s")
                            last = now
        if path.stat().st_size < size:
            raise IOError("下载中断，请重试")
        if "lfs" in info:
            with path.open("rb") as src:
                valid = hashlib.file_digest(src, "sha256").hexdigest() == info["lfs"]["sha256"]
        else:
            valid = hashlib.sha1(f"blob {size}\0".encode() + path.read_bytes()).hexdigest() == info["blobId"]
        if not valid:
            path.unlink()
            raise IOError(f"{filename} 校验失败，请重试")
        done += size
    if not _complete_model(stage):
        raise IOError("模型文件不完整")
    stage.rename(target)
    return target
