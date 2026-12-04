"""主程序：热键监听 → 录音 → 离线识别 → 上屏"""
import argparse
import logging
import logging.handlers
import os
import sys
import threading
import time

import keyboard

from . import __version__, feedback
from .audio import Recorder
from .config import Config, load_config
from .keys import match_hotkey
from .output import type_text
from .transcriber import Transcriber

logger = logging.getLogger("vibe_talking")

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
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

    if sys.stdout is not None:  # pythonw 后台运行时无控制台
        ch = logging.StreamHandler()
        ch.setFormatter(fmt)
        root.addHandler(ch)


class VibeTalkingApp:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.recorder = Recorder(cfg.sample_rate)
        self.transcriber = Transcriber(cfg)
        self.busy = False

    # ---- 热键回调（keyboard 会传入 event 参数）----
    def _match(self, event) -> bool:
        """收紧 keyboard 库的宽松匹配：左右 Ctrl 扫描码相同，需按事件名区分"""
        name = getattr(event, "name", None)
        if any(match_hotkey(hk, name) for hk in self.cfg.hotkeys):
            return True
        logger.debug("忽略按键事件: %s", name)
        return False

    def start_record(self, _event=None):
        if not self._match(_event):
            return
        if self.recorder.active or self.busy:
            return  # 忽略按键自动重复
        self.recorder.start()
        feedback.beep(880, 80)
        logger.info("● 录音中...")

    def stop_record(self, _event=None):
        if not self._match(_event):
            return
        if not self.recorder.active:
            return
        audio = self.recorder.stop()
        if audio.size < self.cfg.sample_rate * self.cfg.min_record_sec:
            feedback.beep(330, 180)
            logger.info("（按住时间太短，请按住 %s 不放，说完再松开）",
                        " / ".join(h.upper() for h in self.cfg.hotkeys))
            return
        threading.Thread(target=self._process, args=(audio,), daemon=True).start()

    def _process(self, audio):
        self.busy = True
        try:
            t0 = time.time()
            text = self.transcriber.transcribe(audio)
            dt = time.time() - t0
            if text:
                logger.info("▶ %s  (%.2fs)", text, dt)
                type_text(text, restore_delay=self.cfg.paste_restore_delay)
                feedback.beep(1320, 80)
            else:
                logger.info("（未识别到内容）")
                feedback.beep(330, 180)
        except Exception:
            logger.exception("识别/上屏失败")
        finally:
            self.busy = False

    def run(self):
        for hk in self.cfg.hotkeys:
            keyboard.on_press_key(hk, self.start_record, suppress=False)
            keyboard.on_release_key(hk, self.stop_record, suppress=False)

        logger.info("就绪：按住 [%s] 说话，松开自动输入；[%s] 退出。",
                    " 或 ".join(h.upper() for h in self.cfg.hotkeys),
                    self.cfg.quit_key.upper())
        keyboard.wait(self.cfg.quit_key)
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
    logger.info("识别耗时 %.2fs: %r", time.time() - t0, text)


def main(argv=None):
    setup_logging()
    parser = argparse.ArgumentParser(
        prog="vibe-talking", description="Windows 离线语音输入工具（按住热键说话，松开自动上屏）")
    parser.add_argument("--config", default=os.path.join(PROJECT_ROOT, "config.json"),
                        help="配置文件路径（默认项目根目录 config.json）")
    parser.add_argument("--test", action="store_true", help="录 3 秒并识别后退出（自测）")
    parser.add_argument("--hotkey", action="append", dest="hotkeys",
                        help="覆盖按住说话的键（可多次指定，如 --hotkey 'right ctrl'）")
    args = parser.parse_args(argv)

    cfg = load_config(args.config)
    if args.hotkeys:
        cfg.hotkeys = args.hotkeys

    logger.info("vibe-talking v%s 启动，配置文件：%s（%s）", __version__,
                args.config, "存在" if os.path.isfile(args.config) else "不存在，使用默认值")
    app = VibeTalkingApp(cfg)

    if args.test:
        self_test(app)
    else:
        app.run()


if __name__ == "__main__":
    main()
