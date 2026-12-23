"""麦克风录音"""
import numpy as np
import sounddevice as sd


class Recorder:
    """流式麦克风录音器：start() 开始，stop() 返回 float32 波形"""

    def __init__(self, sample_rate: int = 16000, device=None):
        self.sample_rate = sample_rate
        self.frames = []
        self.active = False
        self.stream = sd.InputStream(
            device=device,
            samplerate=sample_rate,
            channels=1,
            dtype="float32",
            callback=self._callback,
        )
        self.stream.start()

    def _callback(self, indata, frames, time_info, status):
        if self.active:
            self.frames.append(indata.copy())

    def start(self):
        self.frames = []
        self.active = True

    def stop(self) -> np.ndarray:
        self.active = False
        if not self.frames:
            return np.zeros(0, dtype=np.float32)
        return np.concatenate(self.frames, axis=0).flatten()
