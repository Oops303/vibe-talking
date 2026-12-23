"""Private stdin/stdout protocol for the WinUI host."""
import json
import logging
import queue
import sys
import threading
import time
from pathlib import Path

from vibe_talking.app import VibeTalkingApp, setup_logging
from vibe_talking.catalog import MODELS, download, local
from vibe_talking.config import Config
from vibe_talking.gpu import select_gpu
from vibe_talking.model_cache import cache_directory
import keyboard
import sounddevice as sd

write_lock = threading.Lock()


def send(kind, **fields):
    with write_lock:
        print(json.dumps(dict(kind=kind, **fields)), flush=True)


def speech(status, text=""):
    send("speech", status=status, text=text)


class Service:
    def __init__(self):
        self.root = cache_directory()
        self.engine = None
        self.active = ""
        self.paused = False
        self.lock = threading.Lock()
        self.cancel = threading.Event()
        self.commands = queue.Queue()
        self.cfg = Config()
        self.mic = None

    def key(self, event):
        with self.lock:
            if self.engine and not self.paused and not self.testing:
                if event.event_type == keyboard.KEY_DOWN:
                    self.engine.start_record(event)
                elif event.event_type == keyboard.KEY_UP:
                    self.engine.stop_record(event)

    def detach(self):
        if self.engine:
            self.engine.recorder.stream.close()
        self.engine = None
        self.active = ""

    def meter(self):
        while True:
            time.sleep(.1)
            engine = self.engine
            if engine and engine.recorder.active:
                frames = engine.recorder.frames
                send("level", value=min(100, int(abs(frames[-1]).max()*400)) if frames else 0)

    def state(self, status):
        send("state", active=self.active, paused=self.paused, status=status,
             directory=str(self.root), models=[
                 dict(name=n, size=size, gb=gb, desc=desc, installed=bool(local(self.root, n)))
                 for n, (size, gb, desc) in MODELS.items()])

    def handle(self, msg):
        op = msg["op"]
        name = msg.get("name", "")
        if op == "test":
            with self.lock:
                if not self.engine or self.engine._recording_key or self.engine._busy:
                    return "请先启用模型并结束录音"
                recorder = self.engine.recorder
                self.testing = True
                recorder.start()
            try:
                time.sleep(3)
            finally:
                with self.lock:
                    recorder.stop()
                    recorder.frames.clear()
                    self.testing = False
            return "麦克风测试结束"
        with self.lock:
            if self.engine and (self.engine._recording_key or self.engine._busy):
                return "请等待本次语音输入结束"
            if op == "pause":
                self.paused = not self.paused
                return "已暂停" if self.paused else "已恢复"
            if op == "settings":
                self.cfg = Config.from_dict(msg)
                self.mic = msg.get("mic")
                self.root = Path(msg["directory"] or cache_directory())
                self.detach()
                if name not in MODELS or not local(self.root, name):
                    return "请选择本地模型或下载推荐模型"
            elif op not in ("use", "remove") or name not in MODELS:
                return "未知操作"
            path = local(self.root, name)
            if op == "remove":
                if not path or not path.resolve().is_relative_to(self.root.resolve()):
                    return "未找到本地模型"
                if name == self.active:
                    self.detach()
                for item in ("model.bin", "tokenizer.json", "config.json", "vocabulary.json",
                             "vocabulary.txt", "preprocessor_config.json"):
                    (path / item).unlink(missing_ok=True)
                if not any(path.iterdir()):
                    path.rmdir()
                return f"已删除 {name}"
            self.detach()
        if path is None:
            path = download(self.root, name, self.cancel,
                            lambda percent, speed: send("progress", value=percent, status=speed))
        if self.cancel.is_set():
            return "已取消"
        send("progress", value=100, status="正在加载模型和麦克风…")
        self.cfg.model_size = str(path.resolve())
        engine = VibeTalkingApp(self.cfg, self.mic)
        engine.notify = speech
        with self.lock:
            self.engine = engine
            self.active = name
            self.paused = False
        return "就绪"

    def read(self):
        for line in sys.stdin:
            msg = json.loads(line)
            if msg["op"] == "cancel":
                self.cancel.set()
            else:
                self.commands.put(msg)
        self.cancel.set()
        self.commands.put(None)

    def run(self):
        self.testing = False
        threading.Thread(target=self.meter, daemon=True).start()
        threading.Thread(target=self.read, daemon=True).start()
        try:
            gpu, recommended, _ = select_gpu("auto", "auto")
            device = f"{gpu.name}  ·  {gpu.memory_mib / 1024:.1f} GB"
        except Exception as exc:
            recommended, device = "", str(exc)
        mics = {str(i): d["name"] for i, d in enumerate(sd.query_devices()) if d["max_input_channels"]}
        keyboard.hook(self.key)
        keyboard.add_hotkey(self.cfg.quit_key, lambda: send("quit"))
        send("init", gpu=device, recommended=recommended, mics=mics)
        while (msg := self.commands.get()) is not None:
            try:
                status = self.handle(msg)
            except InterruptedError:
                status = "已取消下载，再次下载可续传"
            except Exception as exc:
                logging.exception("Engine operation failed")
                status = str(exc)[:200]
            self.cancel.clear()
            self.state(status)
        while self.engine and self.engine._busy:
            time.sleep(.1)
        self.detach()


if __name__ == "__main__":
    if "--check" in sys.argv:
        from vibe_talking.gpu import check_cuda_libraries
        from faster_whisper.vad import get_vad_model
        check_cuda_libraries()
        get_vad_model()
    elif sys.stdin and not sys.stdin.isatty():
        setup_logging()
        Service().run()
