"""声音提示（Windows）：开始=中音，成功=高音，失败=低音"""
import threading

import winsound


def beep(freq: int = 880, ms: int = 100):
    threading.Thread(target=winsound.Beep, args=(freq, ms), daemon=True).start()
