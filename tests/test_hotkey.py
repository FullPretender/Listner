import time
from types import SimpleNamespace

from listner.hotkey import (
    HotkeyCapture,
    HotkeyMatcher,
    canonical_name,
    format_combo,
    parse_combo,
    pretty_combo,
)


def make(mode, combo="ctrl+alt+space", debounce=0.0):
    calls = []
    m = HotkeyMatcher(
        combo,
        mode,
        on_toggle=lambda: calls.append("toggle"),
        on_hold_start=lambda: calls.append("start"),
        on_hold_stop=lambda: calls.append("stop"),
        release_debounce=debounce,
    )
    return m, calls


def press_combo(m, keys=("ctrl", "alt", "space")):
    for k in keys:
        m.press(k)


def release_combo(m, keys=("space", "alt", "ctrl")):
    for k in keys:
        m.release(k)


def test_parse_and_format_roundtrip():
    assert parse_combo("Ctrl + Alt+Space") == frozenset({"ctrl", "alt", "space"})
    assert format_combo({"space", "alt", "ctrl"}) == "ctrl+alt+space"
    assert pretty_combo("ctrl+alt+space") == "Ctrl+Alt+Space"
    assert pretty_combo("ctrl+d") == "Ctrl+D"


def test_canonical_names():
    key = SimpleNamespace(name="ctrl_l")
    assert canonical_name(key) == "ctrl"
    assert canonical_name(SimpleNamespace(name="alt_gr")) == "alt"
    assert canonical_name(SimpleNamespace(name="space")) == "space"
    assert canonical_name(SimpleNamespace(char="В")) == "d"  # Russian layout
    assert canonical_name(SimpleNamespace(char="\x04")) == "d"  # control char with Ctrl held
    assert canonical_name(SimpleNamespace(char=None, vk=65437)) == "vk65437"


def test_toggle_fires_once_despite_autorepeat():
    m, calls = make("toggle")
    press_combo(m)
    for _ in range(20):  # auto-repeat
        m.press("space")
    release_combo(m)
    assert calls == ["toggle"]
    press_combo(m)
    release_combo(m)
    assert calls == ["toggle", "toggle"]


def test_hold_start_stop():
    m, calls = make("hold")
    press_combo(m)
    for _ in range(10):
        m.press("space")
    assert calls == ["start"]
    m.release("space")
    assert calls == ["start", "stop"]
    m.release("alt")
    m.release("ctrl")
    assert calls == ["start", "stop"]


def test_hold_stops_when_modifier_released_first():
    m, calls = make("hold")
    press_combo(m)
    m.release("ctrl")
    assert calls == ["start", "stop"]


def test_partial_combo_does_not_trigger():
    m, calls = make("toggle")
    m.press("ctrl")
    m.press("space")
    assert calls == []


def test_extra_modifier_still_triggers():
    m, calls = make("toggle")
    m.press("shift")
    press_combo(m)
    assert calls == ["toggle"]


def test_mode_switch_applies_on_next_press():
    m, calls = make("toggle")
    press_combo(m)
    release_combo(m)
    m.configure("ctrl+alt+space", "hold")
    press_combo(m)
    release_combo(m)
    assert calls == ["toggle", "start", "stop"]


def test_mode_switch_while_active_uses_original_mode():
    m, calls = make("hold")
    press_combo(m)
    m.configure("ctrl+alt+space", "toggle")
    release_combo(m)
    assert calls == ["start", "stop"]


def test_debounce_ignores_release_press_pair():
    m, calls = make("hold", debounce=0.1)
    press_combo(m)
    m.release("space")  # fake release from auto-repeat ...
    m.press("space")  # ... immediately followed by a press
    time.sleep(0.2)
    assert calls == ["start"]
    m.release("space")
    time.sleep(0.2)
    assert calls == ["start", "stop"]


def test_toggle_debounce_does_not_double_fire():
    m, calls = make("toggle", debounce=0.1)
    press_combo(m)
    m.release("space")
    m.press("space")
    time.sleep(0.2)
    assert calls == ["toggle"]


def test_reset_clears_state():
    m, calls = make("hold")
    press_combo(m)
    m.reset()
    press_combo(m)
    assert calls == ["start", "start"]


def test_capture_collects_combo_after_all_released():
    done = []
    cap = HotkeyCapture(done.append)
    for k in ("ctrl", "shift", "f9"):
        cap.press(k)
    cap.release("f9")
    cap.release("shift")
    assert done == []
    cap.release("ctrl")
    assert done == ["ctrl+shift+f9"]


def test_capture_escape_cancels():
    done = []
    cap = HotkeyCapture(done.append)
    cap.press("esc")
    cap.release("esc")
    assert done == [None]
