"""Exercise the native IBus factory and key dispatch on a private D-Bus session."""
from types import SimpleNamespace

from vibe_talking.ibus_engine import ENGINE, IBus, register_engine
from gi.repository import Gio


def main():
    IBus.init()
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    calls = []
    session = SimpleNamespace(
        warm_up=lambda: calls.append("focus"),
        press=lambda _, key: calls.append(("press", key)),
        release=lambda _, key: calls.append(("release", key)),
        cancel=lambda _: None,
    )
    factory = register_engine(SimpleNamespace(get_connection=lambda: bus, request_name=lambda *_: None), session)
    try:
        engine = factory.create_engine(ENGINE)
        assert engine.get_property("has-focus-id")
        engine.do_focus_in_id("/org/freedesktop/IBus/InputContext/1", "gtk4-im:test")
        assert engine.do_process_key_event(IBus.KEY_F9, 0, 0)
        assert engine.do_process_key_event(IBus.KEY_F9, 0, IBus.ModifierType.RELEASE_MASK)
        engine.do_focus_out_id("/org/freedesktop/IBus/InputContext/1")
        assert not engine.do_process_key_event(IBus.KEY_F9, 0, 0)
        assert calls == ["focus", ("press", IBus.KEY_F9), ("release", IBus.KEY_F9)]
        print("IBus factory, focus changes and hotkey dispatch: OK")
    finally:
        factory.destroy()


if __name__ == "__main__":
    main()
