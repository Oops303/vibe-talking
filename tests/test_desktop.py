from types import SimpleNamespace
import time
import pytest

pytest.importorskip("PySide6")
from vibe_talking import desktop as d, app, audio, transcriber
from vibe_talking.config import Config


def test_hotkey_and_active_model_removal(tmp_path, monkeypatch):
    qt = d.QApplication.instance() or d.QApplication([])
    monkeypatch.setattr(d, "BASE", tmp_path)
    folder = tmp_path / "whisper-tiny"
    folder.mkdir()
    for file in ["config.json", "model.bin", "tokenizer.json", "vocabulary.txt"]:
        (folder / file).write_bytes(b"x")
    monkeypatch.setattr(d.keyboard, "hook", lambda fn: lambda: None)
    monkeypatch.setattr(app.feedback, "beep", lambda *a: None)
    monkeypatch.setattr(app, "focused_target", lambda: (1, 2))
    sent = []
    monkeypatch.setattr(app, "type_text", lambda text, target, **kw: sent.append((text, target)) or True)
    monkeypatch.setattr(audio, "Recorder", lambda rate: SimpleNamespace(
        start=lambda: None, stop=lambda: SimpleNamespace(size=16000),
        stream=SimpleNamespace(close=lambda: None), active=False))
    monkeypatch.setattr(transcriber, "Transcriber", lambda cfg: SimpleNamespace(transcribe=lambda a: "hello"))
    w = d.Window(Config(), testing=True)
    w.root = tmp_path
    w.complete(app.VibeTalkingApp(w.cfg), "tiny")
    w.key(d.keyboard.KeyboardEvent("down", 67, "f9"))
    assert w.status.text() == "录音中"
    w.key(d.keyboard.KeyboardEvent("up", 67, "f9"))
    for _ in range(100):
        qt.processEvents()
        if w.last.toPlainText() and not w.engine._busy:
            break
        time.sleep(.01)
    assert sent == [("hello", (1, 2))]
    assert w.last.toPlainText() == "hello"
    monkeypatch.setattr(d.QMessageBox, "question", lambda *args: d.QMessageBox.Yes)
    w.rows["tiny"][2].click()
    assert not folder.exists() and w.engine is None
    w.hud.hide()
    w.timer.stop()


def test_compact_navigation_and_model_actions(tmp_path, monkeypatch):
    qt = d.QApplication.instance() or d.QApplication([])
    monkeypatch.setattr(d, "BASE", tmp_path)
    w = d.Window(Config(), testing=True)
    w.setAttribute(d.Qt.WA_DontShowOnScreen)
    w.setStyleSheet(d.STYLE)
    w.root = tmp_path
    w.recommended = "large-v3-turbo"
    w.refresh()
    w.tabs.button(1).click()
    w.resize(700, 500)
    w.show()
    qt.processEvents()
    assert w.tabs.button(1).accessibleName() == "模型管理"
    assert not w.tabs.button(1).text()
    assert w.findChild(d.QScrollArea).horizontalScrollBar().maximum() == 0
    assert all(remove.isHidden() for _, _, remove in w.rows.values())
    w.resize(980, 744)
    qt.processEvents()
    assert w.tabs.button(1).text().strip() == "模型管理"
    w.timer.stop()
    w.hide()
