"""Exercise the native IBus factory and key dispatch on a private D-Bus session."""
import sys
import time
from types import SimpleNamespace

from vibe_talking.ibus_engine import ENGINE, IBus, register_engine
from gi.repository import Gio


def check_installed():
    for attempt in range(20):
        bus = IBus.Bus.new()
        if bus.is_connected():
            break
        bus.destroy()
        time.sleep(1)
    else:
        raise RuntimeError("The isolated IBus daemon did not start")

    assert any(engine.get_name() == ENGINE for engine in bus.list_engines()), "IBus did not find the installed component"
    assert bus.set_global_engine(ENGINE), "IBus could not activate the installed component"
    for attempt in range(10):
        engine = bus.get_global_engine()
        if engine and engine.get_name() == ENGINE:
            print("Installed IBus input source: OK")
            return
        time.sleep(1)
    raise RuntimeError("IBus did not select the installed input source")


def main():
    IBus.init()
    if sys.argv[1:] == ["--installed"]:
        check_installed()
        return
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
