"""麦克风状态自检：设备、静音、音量、拾音电平

用法：python tools/mic_check.py
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from vibe_talking.bootstrap import setup

setup()

import numpy as np  # noqa: E402
import sounddevice as sd  # noqa: E402

print("=== input devices ===")
print(sd.query_devices())

print("=== default mic status ===")
try:
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    from comtypes import CLSCTX_ALL

    mic = AudioUtilities.GetMicrophone()
    vol = mic.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None) \
        .QueryInterface(IAudioEndpointVolume)
    print(f"muted: {vol.GetMute()}  volume: {vol.GetMasterVolumeLevelScalar():.2f}")
except Exception as e:
    print(f"(pycaw check skipped: {e})")

print("=== record 5s, speak now ===")
rec = []
with sd.InputStream(samplerate=16000, channels=1, dtype="float32") as s:
    for _ in range(5):
        d, _ = s.read(16000)
        rec.append(d.copy())
a = np.concatenate(rec)
print(f"peak: {float(np.abs(a).max()):.6f}  rms: {float(np.sqrt((a**2).mean())):.6f}")
if float(np.abs(a).max()) < 0.001:
    print("!! signal almost zero: check Fn mic-mute key / privacy settings")
else:
    print("OK: mic signal detected")
