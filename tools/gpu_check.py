"""GPU 环境自检：验证 CUDA 可用 + 模型识别正常

用法：python tools/gpu_check.py
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from vibe_talking.bootstrap import setup

setup()

import ctranslate2  # noqa: E402
from vibe_talking.config import load_config  # noqa: E402
from vibe_talking.transcriber import Transcriber  # noqa: E402

print("CUDA devices:", ctranslate2.get_cuda_device_count())

wav = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "tests", "data", "sample_en.wav")
if not os.path.isfile(wav):
    print(f"sample wav not found: {wav} (skip transcription test)")
    sys.exit(0)

import numpy as np  # noqa: E402

cfg = load_config()
cfg.language = "en"
cfg.initial_prompt = ""
tr = Transcriber(cfg)

try:
    import soundfile as sf
    audio, sr = sf.read(wav, dtype="float32")
except Exception:
    import av
    with av.open(wav) as c:
        resampler = av.AudioResampler(format="flt", layout="mono", rate=16000)
        chunks = []
        for frame in c.decode(audio=0):
            for rf in resampler.resample(frame):
                chunks.append(rf.to_ndarray().flatten())
        audio = np.concatenate(chunks)
        sr = 16000

if audio.ndim > 1:
    audio = audio.mean(axis=1)
if sr != 16000:
    import samplerate  # 仅在采样率不匹配时需要
    audio = samplerate.resample(audio, 16000 / sr, "sinc_fastest")
    sr = 16000

t0 = time.time()
text = tr.transcribe(audio.astype(np.float32))
print(f"transcribed in {time.time()-t0:.2f}s: {text!r}")
