"""Wayland dictation through an explicitly selected IBus input source."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
from importlib.util import find_spec
from itertools import count
import logging
import os
from pathlib import Path

import gi

gi.require_version("IBus", "1.0")
from gi.repository import GLib, IBus  # noqa: E402

from .config import load_config  # noqa: E402

BUS_NAME = "org.freedesktop.IBus.VibeTalking"
ENGINE = "vibe-talking"
logger = logging.getLogger(__name__)


class Dictation:
    def __init__(self, cfg):
        self.cfg = cfg
        self.capture = None
        self.busy = False
        self.model = None
        self.worker = ThreadPoolExecutor(max_workers=1)

    def warm_up(self):
        if self.model is None and not self.busy:
            self.busy = True
            self.worker.submit(self.load_model).add_done_callback(
                lambda result: GLib.idle_add(self.model_ready, result))

    def load_model(self):
        from .transcriber import Transcriber

        return Transcriber(self.cfg)

    def model_ready(self, result):
        self.busy = False
        try:
            self.model = result.result()
            logger.info("模型就绪，按住 F9 或右 Control 开始听写。")
        except Exception:
            logger.exception("模型启动失败，再按热键时可重试")
        return False

    def press(self, engine, key):
        if self.capture or self.busy:
            return
        if self.model is None:
            self.warm_up()
            return
        try:
            from .audio import Recorder

            recorder = Recorder(self.cfg.sample_rate)
            recorder.start()
        except Exception:
            logger.exception("无法开始录音")
            return
        self.capture = (engine, engine.focus, key, recorder)
        logger.info("录音中")

    def release(self, engine, key):
        if not self.capture or self.capture[:3] != (engine, engine.focus, key):
            return
        _, focus, _, recorder = self.capture
        self.capture = None
        try:
            recorder.stream.stop()
            audio = recorder.stop()
        except Exception:
            logger.exception("录音结束失败")
            return
        finally:
            try:
                recorder.stream.close()
            except Exception:
                logger.exception("关闭录音失败")

        duration = audio.size / self.cfg.sample_rate
        logger.info("录音结束：%.2f 秒", duration)
        if duration < self.cfg.min_record_sec:
            return
        self.busy = True
        self.worker.submit(self.model.transcribe, audio).add_done_callback(
            lambda result: GLib.idle_add(self.finish, engine, focus, result))

    def cancel(self, engine):
        if self.capture and self.capture[0] is engine:
            _, _, _, recorder = self.capture
            self.capture = None
            try:
                recorder.stream.close()
            except Exception:
                logger.exception("关闭录音失败")

    def finish(self, engine, focus, result):
        self.busy = False
        try:
            text = result.result()
            if text and focus == engine.focus and engine.context:
                engine.commit_text(IBus.Text.new_from_string(text))
                logger.info("已提交 %d 字符", len(text))
            elif text:
                logger.info("焦点已变化，跳过上屏")
            else:
                logger.info("未识别到内容")
        except Exception:
            logger.exception("听写失败")
        return False


def register_engine(bus, session):
    class Engine(IBus.Engine):
        __gtype_name__ = "VibeTalkingEngine"

        def __init__(self, **properties):
            super().__init__(has_focus_id=True, **properties)
            self.context = None
            self.focus = 0
            self.private_input = False

        def do_focus_in_id(self, object_path, client):
            session.cancel(self)
            self.focus += 1
            self.context = object_path if client != "fake" else None
            if self.context:
                session.warm_up()

        def do_focus_out_id(self, object_path):
            if object_path == self.context:
                self.do_disable()

        def do_disable(self):
            session.cancel(self)
            self.context = None
            self.focus += 1

        def do_reset(self):
            session.cancel(self)
            self.focus += 1

        def do_set_content_type(self, purpose, hints):
            self.private_input = (
                purpose in (IBus.InputPurpose.PASSWORD, IBus.InputPurpose.PIN)
                or bool(hints & IBus.InputHints.PRIVATE)
            )
            if self.private_input:
                session.cancel(self)
                self.focus += 1

        def do_process_key_event(self, keyval, keycode, state):
            hotkeys = (IBus.KEY_F9, IBus.KEY_Control_R)
            if keyval not in hotkeys or self.context is None or self.private_input:
                return False
            if state & IBus.ModifierType.RELEASE_MASK:
                session.release(self, keyval)
            else:
                session.press(self, keyval)
            return keyval == IBus.KEY_F9

    factory = IBus.Factory.new(bus.get_connection())
    paths = count(1)

    def create_engine(_factory, name):
        if name == ENGINE:
            return Engine(connection=bus.get_connection(), engine_name=name,
                          object_path=f"/org/freedesktop/IBus/VibeTalking/Engine/{next(paths)}")
        return None

    factory.connect("create-engine", create_engine)
    bus.request_name(BUS_NAME, 0)
    return factory


def main(argv=None):
    parser = argparse.ArgumentParser(description="vibe-talking IBus 输入源")
    parser.add_argument("--check", action="store_true", help="检查 IBus 和识别依赖，不打开麦克风")
    args = parser.parse_args(argv)
    if args.check:
        from . import transcriber  # noqa: F401

        assert IBus.Engine and IBus.InputHints.PRIVATE
        if find_spec("sounddevice") is None:
            raise RuntimeError("找不到录音依赖 sounddevice。")
        ctypes.CDLL("libportaudio.so.2")
        print("vibe-talking Ubuntu: OK")
        return 0

    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "vibe-talking"
    state.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=state / "ubuntu.log", encoding="utf-8", level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(message)s")
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "vibe-talking/config.json"

    IBus.init()
    bus = IBus.Bus.new()
    if not bus.is_connected():
        logger.error("未连接 IBus，请从 Ubuntu 设置选择 vibe-talking 输入源")
        return 1
    loop = GLib.MainLoop()
    bus.connect("disconnected", lambda *_: loop.quit())
    session = Dictation(load_config(config))
    factory = register_engine(bus, session)
    try:
        loop.run()
    finally:
        factory.destroy()
        session.worker.shutdown(wait=False, cancel_futures=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
