from types import SimpleNamespace

import keyboard
from keyboard._generic import GenericListener

from vibe_talking import app, audio, transcriber
from vibe_talking.config import Config


def test_keyboard_dispatcher_delivers_press_and_release(monkeypatch):
    listener = GenericListener()
    calls = []
    monkeypatch.setattr(listener, "start_if_necessary", lambda: None)
    monkeypatch.setattr(keyboard, "_listener", listener)

    def press_and_release(_hotkey):
        listener.invoke_handlers(keyboard.KeyboardEvent(keyboard.KEY_DOWN, 67, "f9"))
        listener.invoke_handlers(keyboard.KeyboardEvent(keyboard.KEY_UP, 67, "f9"))

    monkeypatch.setattr(keyboard, "wait", press_and_release)
    instance = app.VibeTalkingApp.__new__(app.VibeTalkingApp)
    instance.cfg = Config()
    instance.start_record = lambda event: calls.append(("start", event.name))
    instance.stop_record = lambda event: calls.append(("stop", event.name))

    instance.run()

    assert calls == [("start", "f9"), ("stop", "f9")]
    assert listener.handlers == []


def test_only_starting_key_can_submit_recording(monkeypatch):
    calls = []
    recorder = SimpleNamespace(
        start=lambda: calls.append("start"),
        stop=lambda: SimpleNamespace(size=16000),
    )
    workers = []

    def make_thread(*, target, args, daemon):
        return SimpleNamespace(start=lambda: workers.append((target, args)))

    monkeypatch.setattr(audio, "Recorder", lambda rate: recorder)
    monkeypatch.setattr(transcriber, "Transcriber", lambda cfg: None)
    monkeypatch.setattr(app, "focused_target", lambda: (5, 6))
    monkeypatch.setattr(app.feedback, "beep", lambda *args: None)
    monkeypatch.setattr(app.threading, "Thread", make_thread)
    instance = app.VibeTalkingApp(Config())
    f9 = SimpleNamespace(name="f9")
    ctrl = SimpleNamespace(name="right ctrl")

    instance.start_record(f9)
    instance.start_record(f9)
    instance.start_record(ctrl)
    instance.stop_record(ctrl)
    assert not workers
    instance.stop_record(f9)
    instance.stop_record(f9)
    instance.start_record(ctrl)

    assert calls == ["start"]
    assert len(workers) == 1
    assert workers[0][1][1] == (5, 6)


def test_processing_keeps_transcript_out_of_logs(monkeypatch, caplog):
    monkeypatch.setattr(audio, "Recorder", lambda rate: None)
    monkeypatch.setattr(transcriber, "Transcriber",
                        lambda cfg: SimpleNamespace(transcribe=lambda _: "识别原文"))
    monkeypatch.setattr(app, "type_text", lambda *args, **kwargs: False)
    beeps = []
    monkeypatch.setattr(app.feedback, "beep", lambda freq, ms: beeps.append(freq))
    instance = app.VibeTalkingApp(Config())

    with caplog.at_level("INFO"):
        instance._process(None, (5, 6))

    assert "识别原文" not in caplog.text
    assert "4 字符" in caplog.text
    assert beeps == [330]
