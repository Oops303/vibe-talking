"""用仓库的 WAV 样本检查 GPU 自动选型和实际识别。"""
import logging
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vibe_talking.config import load_config  # noqa: E402
from vibe_talking.transcriber import Transcriber  # noqa: E402
from faster_whisper.audio import decode_audio  # noqa: E402


def main():
    logging.basicConfig(level=logging.INFO)
    cfg = load_config(ROOT / "config.json")
    cfg.language = "en"
    model = Transcriber(cfg)
    audio = decode_audio(str(ROOT / "tests" / "data" / "sample_en.wav"))
    start = time.perf_counter()
    text = model.transcribe(audio)
    if not text:
        raise SystemExit("The GPU test did not recognize any speech.")
    print(f"Transcribed in {time.perf_counter() - start:.2f}s: {text!r}")


if __name__ == "__main__":
    main()
