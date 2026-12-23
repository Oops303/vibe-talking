"""主程序：热键监听 → 录音 → 离线识别 → 上屏"""
import argparse
import logging
import logging.handlers
import os
import sys
import threading
import time

from . import __version__, feedback
from .config import Config, load_config
from .keys import match_hotkey
from .output import focused_target, type_text

logger = logging.getLogger("vibe_talking")

PROJECT_ROOT = (os.path.dirname(sys.executable) if getattr(sys, "frozen", False)
                else os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LOG_DIR = os.path.join(PROJECT_ROOT, "logs")


def setup_logging():
    os.makedirs(LOG_DIR, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    root = logging.getLogger()
    root.setLevel(logging.INFO)

    fh = logging.handlers.RotatingFileHandler(
        os.path.join(LOG_DIR, "vibe-talking.log"),
        maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    fh.setFormatter(fmt)
    root.addHandler(fh)

    if sys.stderr is not None:  # pythonw 后台运行时无控制台
        ch = logging.StreamHandler()
        ch.setFormatter(fmt)
        root.addHandler(ch)


class VibeTalkingApp:
    def notify(self, status, text=""):
        pass

    def __init__(self, cfg: Config, device=None):
        from .audio import Recorder
        from .transcriber import Transcriber

        self.cfg = cfg
        self.transcriber = Transcriber(cfg)
        self.recorder = Recorder(cfg.sample_rate) if device is None else Recorder(cfg.sample_rate, device)
        self._lock = threading.Lock()
        self._recording_key = None
        self._target = None
        self._busy = False

    # ---- 热键回调（keyboard 会传入 event 参数）----
    def _event_key(self, event):
        """收紧 keyboard 库的宽松匹配：左右 Ctrl 扫描码相同，需按事件名区分"""
        name = getattr(event, "name", None)
        if any(match_hotkey(hk, name) for hk in self.cfg.hotkeys):
            return "".join(name.lower().split())
        return None

    def start_record(self, _event=None):
        key = self._event_key(_event)
        with self._lock:
            if key is None or self._recording_key is not None or self._busy:
                return
            self._target = focused_target()
            self.recorder.start()
            self._recording_key = key
        self.notify("录音中")
        feedback.beep(880, 80)
        logger.info("● 录音中...")

    def stop_record(self, _event=None):
        key = self._event_key(_event)
        with self._lock:
            if key is None or key != self._recording_key:
                return
            target = self._target
            self._recording_key = None
            self._target = None
            audio = self.recorder.stop()
            logger.info("录音结束：%.2f 秒", audio.size / self.cfg.sample_rate)
            if audio.size >= self.cfg.sample_rate * self.cfg.min_record_sec:
                self._busy = True
                self.notify("正在识别")
                try:
                    threading.Thread(target=self._process, args=(audio, target), daemon=True).start()
                except RuntimeError:
                    self._busy = False
                    logger.exception("无法启动识别线程")
                    self.notify("识别启动失败")
                    feedback.beep(330, 180)
                return

        self.notify("录音过短")
        feedback.beep(330, 180)
        logger.info("（按住时间太短，请按住 %s 不放，说完再松开）",
                    " / ".join(h.upper() for h in self.cfg.hotkeys))

    def _process(self, audio, target):
        text = ""
        try:
            t0 = time.perf_counter()
            text = self.transcriber.transcribe(audio)
            dt = time.perf_counter() - t0
            if text:
                logger.info("识别完成：%d 字符 (%.2fs)", len(text), dt)
                if type_text(text, target, restore_delay=self.cfg.paste_restore_delay):
                    logger.info("已发送粘贴快捷键")
                    self.notify(f"已发送粘贴 · {len(text)} 字", text)
                    feedback.beep(1320, 80)
                else:
                    logger.info("焦点或剪贴板已变化，跳过粘贴")
                    self.notify("未粘贴，请到首页复制", text)
                    feedback.beep(330, 180)
            else:
                logger.info("（未识别到内容）")
                self.notify("未识别到语音")
                feedback.beep(330, 180)
        except Exception:
            logger.exception("识别/上屏失败")
            self.notify("识别或输入失败", text)
            feedback.beep(330, 180)
        finally:
            with self._lock:
                self._busy = False

    def run(self):
        import keyboard

        def handle_key(event):
            if event.event_type == keyboard.KEY_DOWN:
                self.start_record(event)
            elif event.event_type == keyboard.KEY_UP:
                self.stop_record(event)

        # Separate on_press/on_release hooks short-circuit each other's events.
        unhook = keyboard.hook(handle_key, suppress=False)
        try:
            logger.info("就绪：按住 [%s] 说话，松开自动输入；[%s] 退出。",
                        " 或 ".join(h.upper() for h in self.cfg.hotkeys),
                        self.cfg.quit_key.upper())
            keyboard.wait(self.cfg.quit_key)
        finally:
            unhook()
        logger.info("已退出。")


def self_test(app: VibeTalkingApp, seconds: float = 3.0):
    """录音并识别，用于验证麦克风/模型/识别链路"""
    logger.info("自测：录音 %.0f 秒，请说话 ...", seconds)
    app.recorder.start()
    time.sleep(seconds)
    audio = app.recorder.stop()
    rms = float((audio ** 2).mean() ** 0.5) if audio.size else 0.0
    logger.info("录到 %.2fs，RMS=%.4f", audio.size / app.cfg.sample_rate, rms)
    t0 = time.time()
    text = app.transcriber.transcribe(audio)
    logger.info("识别耗时 %.2fs，%d 字符", time.time() - t0, len(text))
    if sys.stdout is not None:
        print(text)


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(
        prog="vibe-talking", description="Windows 离线语音输入工具（按住热键说话，松开自动上屏）")
    parser.add_argument("--config", default=os.path.join(PROJECT_ROOT, "config.json"),
                        help="配置文件路径（默认项目根目录 config.json）")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--test", action="store_true", help="录 3 秒并识别后退出（自测）")
    modes.add_argument("--check", action="store_true", help="检查运行依赖和 CUDA 运行库，无需麦克风或模型")
    parser.add_argument("--hotkey", action="append", dest="hotkeys",
                        help="覆盖按住说话的键（可多次指定，如 --hotkey 'right ctrl'）")
    args = parser.parse_args(argv)

    try:
        if args.check:
            from . import desktop
            import keyboard  # noqa: F401
            import pyperclip  # noqa: F401
            from faster_whisper.vad import get_vad_model
            from . import audio, transcriber  # noqa: F401
            from .gpu import check_cuda_libraries
            from .model_cache import cache_directory

            check_cuda_libraries()
            get_vad_model()
            desktop.check()
            print(f"vibe-talking {__version__}: OK")
            print(f"模型缓存：{cache_directory()}")
            return 0

        setup_logging()
        cfg = load_config(args.config)
        if args.hotkeys:
            cfg.hotkeys = args.hotkeys

        logger.info("vibe-talking v%s 启动，配置文件：%s（%s）", __version__,
                    args.config, "存在" if os.path.isfile(args.config) else "不存在，使用默认值")
        if not args.test and sys.platform == "win32":
            from .desktop import launch
            return launch(cfg)
        app = VibeTalkingApp(cfg)
        if args.test:
            self_test(app)
        else:
            app.run()
    except Exception:
        logger.exception("vibe-talking 启动或运行失败")
        if sys.stderr is None or (getattr(sys, "frozen", False) and not args.check
                                  and sys.stderr.isatty()):
            import ctypes

            ctypes.windll.user32.MessageBoxW(
                None, f"启动或运行失败。请检查 {LOG_DIR} 中的日志。", "vibe-talking", 0x10)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
