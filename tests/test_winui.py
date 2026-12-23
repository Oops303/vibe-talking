import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows input service")


def test_winui_worker_handles_active_model_and_pause(tmp_path, monkeypatch):
    from windows import engine

    path = tmp_path / "whisper-tiny"
    path.mkdir()
    for name in ["model.bin", "config.json", "tokenizer.json", "vocabulary.txt"]:
        (path / name).write_bytes(b"x")
    calls = []
    fake = SimpleNamespace(
        recorder=SimpleNamespace(stream=SimpleNamespace(close=lambda: calls.append("closed"))),
        _recording_key=None, _busy=False,
        start_record=lambda e: calls.append(e.name))
    monkeypatch.setattr(engine, "VibeTalkingApp", lambda cfg, mic: fake)
    service = engine.Service()
    service.testing = False
    assert service.handle(dict(op="settings", directory=str(tmp_path), name="tiny")) == "就绪"
    event = SimpleNamespace(event_type="down", name="f9")
    service.key(event)
    service.handle(dict(op="pause"))
    service.key(event)
    assert calls == ["f9"]
    fake._busy = True
    service.handle(dict(op="remove", name="tiny"))
    assert path.exists()
    fake._busy = False
    service.handle(dict(op="remove", name="tiny"))
    assert not path.exists()
    assert calls == ["f9", "closed"]
