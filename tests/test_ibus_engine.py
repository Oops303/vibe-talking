from concurrent.futures import Future
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
from types import SimpleNamespace

from vibe_talking.config import Config


def test_recognized_text_only_reaches_original_ibus_focus(monkeypatch):
    repository = SimpleNamespace(IBus=SimpleNamespace(Text=SimpleNamespace(new_from_string=str)), GLib=None)
    with monkeypatch.context() as patch:
        patch.setitem(sys.modules, "gi", SimpleNamespace(require_version=lambda *_: None))
        patch.setitem(sys.modules, "gi.repository", repository)
        source = Path(__file__).resolve().parents[1] / "vibe_talking/ibus_engine.py"
        spec = spec_from_file_location("vibe_talking._ibus_test", source)
        engine_module = module_from_spec(spec)
        spec.loader.exec_module(engine_module)

    session = engine_module.Dictation(Config())
    inserted = []
    engine = SimpleNamespace(focus=2, context="editor", commit_text=inserted.append)
    result = Future()
    result.set_result("测试文字")

    session.finish(engine, 1, result)
    assert inserted == []
    session.finish(engine, 2, result)
    assert inserted == ["测试文字"]
    session.worker.shutdown()
