"""Global hotkey (toggle / hold) on top of pynput, with a pure, testable core."""

from __future__ import annotations

import logging
import threading
from typing import Callable, FrozenSet, Iterable, Optional

log = logging.getLogger(__name__)

MODIFIERS = ("ctrl", "alt", "shift", "super")

# Russian ЙЦУКЕН -> QWERTY, so combos like Ctrl+Alt+D work on the Russian layout too.
_RU_TO_EN = dict(zip("йцукенгшщзхъфывапролджэячсмитьбю", "qwertyuiop[]asdfghjkl;'zxcvbnm,."))
_RU_TO_EN.update({"ё": "`"})

_MODIFIER_ALIASES = {
    "ctrl": "ctrl", "ctrl_l": "ctrl", "ctrl_r": "ctrl", "control": "ctrl",
    "alt": "alt", "alt_l": "alt", "alt_r": "alt", "alt_gr": "alt",
    "shift": "shift", "shift_l": "shift", "shift_r": "shift",
    "cmd": "super", "cmd_l": "super", "cmd_r": "super", "super": "super", "win": "super",
}


def canonical_name(key) -> Optional[str]:
    """Map a pynput key object to a stable, layout-independent name."""
    name = getattr(key, "name", None)  # keyboard.Key.* enum
    if name:
        return _MODIFIER_ALIASES.get(name, name)
    char = getattr(key, "char", None)
    if char:
        char = char.lower()
        if len(char) == 1 and ord(char) < 32:  # control char produced while Ctrl is held
            char = chr(ord(char) + 96)
        return _RU_TO_EN.get(char, char)
    vk = getattr(key, "vk", None)
    if vk is not None:
        return f"vk{vk}"
    return None


def parse_combo(combo: str) -> FrozenSet[str]:
    names = set()
    for part in combo.lower().replace(" ", "").split("+"):
        if not part:
            continue
        names.add(_MODIFIER_ALIASES.get(part, part))
    return frozenset(names)


def format_combo(names: Iterable[str]) -> str:
    names = set(names)
    mods = [m for m in MODIFIERS if m in names]
    rest = sorted(n for n in names if n not in MODIFIERS)
    return "+".join(mods + rest)


def pretty_combo(combo: str) -> str:
    """Human readable: ctrl+alt+space -> Ctrl+Alt+Space."""
    return "+".join(p.capitalize() if len(p) > 1 else p.upper() for p in combo.split("+"))


class HotkeyMatcher:
    """Turns raw press/release events into toggle or hold-start/hold-stop actions.

    Handles X11 auto-repeat (repeated presses while the combo is held) with an
    `active` flag, and ignores release/press pairs shorter than `release_debounce`.
    """

    def __init__(
        self,
        combo: str,
        mode: str,
        on_toggle: Callable[[], None],
        on_hold_start: Callable[[], None],
        on_hold_stop: Callable[[], None],
        release_debounce: float = 0.05,
    ):
        self._combo = parse_combo(combo)
        self._mode = mode
        self._on_toggle = on_toggle
        self._on_hold_start = on_hold_start
        self._on_hold_stop = on_hold_stop
        self._debounce = release_debounce
        self._pressed: set = set()
        self._active = False
        self._active_mode = mode
        self._timer: Optional[threading.Timer] = None
        self._lock = threading.RLock()

    def configure(self, combo: str, mode: str) -> None:
        with self._lock:
            self._combo = parse_combo(combo)
            self._mode = mode

    def reset(self) -> None:
        with self._lock:
            self._cancel_timer()
            self._pressed.clear()
            self._active = False

    def _cancel_timer(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def _fire(self, fn: Callable[[], None]) -> None:
        try:
            fn()
        except Exception:
            log.exception("hotkey callback failed")

    def press(self, name: Optional[str]) -> None:
        if not name:
            return
        with self._lock:
            self._pressed.add(name)
            if name in self._combo:
                self._cancel_timer()  # auto-repeat release/press pair
            if self._active or not self._combo or not self._combo <= self._pressed:
                return
            self._active = True
            self._active_mode = self._mode
            mode = self._mode
        self._fire(self._on_toggle if mode == "toggle" else self._on_hold_start)

    def release(self, name: Optional[str]) -> None:
        if not name:
            return
        with self._lock:
            self._pressed.discard(name)
            if not self._active or name not in self._combo:
                return
            if self._debounce <= 0:
                pass
            else:
                self._cancel_timer()
                self._timer = threading.Timer(self._debounce, self._deactivate)
                self._timer.daemon = True
                self._timer.start()
                return
        self._deactivate()

    def _deactivate(self) -> None:
        with self._lock:
            if not self._active:
                return
            self._timer = None
            self._active = False
            mode = self._active_mode
        if mode == "hold":
            self._fire(self._on_hold_stop)


class HotkeyCapture:
    """Collects a combo: everything pressed until all keys are released."""

    def __init__(self, on_done: Callable[[Optional[str]], None]):
        self._on_done = on_done
        self._pressed: set = set()
        self._seen: set = set()
        self._finished = False

    def press(self, name: Optional[str]) -> None:
        if name and not self._finished:
            self._pressed.add(name)
            self._seen.add(name)

    def release(self, name: Optional[str]) -> None:
        if not name or self._finished:
            return
        self._pressed.discard(name)
        if self._pressed or not self._seen:
            return
        self._finished = True
        if self._seen == {"esc"}:
            self._on_done(None)  # Escape cancels
        else:
            self._on_done(format_combo(self._seen))


class HotkeyListener:
    """Owns the pynput listener thread; routes events to the matcher or a capture."""

    def __init__(
        self,
        combo: str,
        mode: str,
        on_toggle: Callable[[], None],
        on_hold_start: Callable[[], None],
        on_hold_stop: Callable[[], None],
    ):
        self.matcher = HotkeyMatcher(combo, mode, on_toggle, on_hold_start, on_hold_stop)
        self._capture: Optional[HotkeyCapture] = None
        self._listener = None

    def start(self) -> None:
        from pynput import keyboard

        if self._listener is not None:
            return
        self._listener = keyboard.Listener(on_press=self._on_press, on_release=self._on_release)
        self._listener.daemon = True
        self._listener.start()

    def stop(self) -> None:
        if self._listener is not None:
            self._listener.stop()
            self._listener = None
        self.matcher.reset()

    def configure(self, combo: str, mode: str) -> None:
        self.matcher.configure(combo, mode)

    def begin_capture(self, on_done: Callable[[Optional[str]], None]) -> None:
        self.matcher.reset()
        self._capture = HotkeyCapture(lambda c: self._finish_capture(on_done, c))

    def cancel_capture(self) -> None:
        self._capture = None

    def _finish_capture(self, on_done, combo) -> None:
        self._capture = None
        self.matcher.reset()
        on_done(combo)

    def _on_press(self, key) -> None:
        name = canonical_name(key)
        cap = self._capture
        (cap or self.matcher).press(name)

    def _on_release(self, key) -> None:
        name = canonical_name(key)
        cap = self._capture
        (cap or self.matcher).release(name)
