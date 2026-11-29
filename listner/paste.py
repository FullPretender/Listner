"""Clipboard, focus and paste into the active window (X11: xdotool + xclip)."""

from __future__ import annotations

import logging
import shutil
import subprocess
import time
from typing import Callable, Iterable, List, Optional, Sequence

log = logging.getLogger(__name__)

Runner = Callable[..., "subprocess.CompletedProcess"]


def _run(cmd: Sequence[str], input_bytes: Optional[bytes] = None, timeout: float = 3.0):
    return subprocess.run(
        list(cmd),
        input=input_bytes,
        stdout=subprocess.PIPE if input_bytes is None else subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=timeout,
    )


def tools_available() -> dict:
    return {"xdotool": shutil.which("xdotool") is not None, "xclip": shutil.which("xclip") is not None}


# ---- windows ----
def get_active_window(run: Runner = _run) -> Optional[int]:
    try:
        out = run(["xdotool", "getactivewindow"]).stdout
        return int(out.decode().strip())
    except Exception:
        return None


def get_window_classes(wid: int, run: Runner = _run) -> List[str]:
    """WM_CLASS entries, lowercased (e.g. ['gnome-terminal-server', 'gnome-terminal'])."""
    try:
        out = run(["xprop", "-id", str(wid), "WM_CLASS"]).stdout.decode()
    except Exception:
        return []
    if "=" not in out:
        return []
    return [p.strip().strip('"').lower() for p in out.split("=", 1)[1].split(",") if p.strip()]


def is_terminal_class(classes: Iterable[str], terminal_classes: Iterable[str]) -> bool:
    terminal_classes = [t.lower() for t in terminal_classes]
    for cls in classes:
        for term in terminal_classes:
            if term and term in cls:
                return True
    return False


def paste_keys(classes: Iterable[str], terminal_classes: Iterable[str]) -> str:
    return "ctrl+shift+v" if is_terminal_class(classes, terminal_classes) else "ctrl+v"


# ---- clipboard ----
def get_clipboard(run: Runner = _run) -> Optional[str]:
    """Current text clipboard, or None if empty / not text."""
    try:
        res = run(["xclip", "-selection", "clipboard", "-o"])
        if res.returncode != 0:
            return None
        return res.stdout.decode("utf-8")
    except Exception:
        return None


def set_clipboard(text: str, run: Runner = _run) -> bool:
    try:
        return run(["xclip", "-selection", "clipboard", "-i"], input_bytes=text.encode("utf-8")).returncode == 0
    except Exception:
        log.exception("xclip failed")
        return False


# ---- paste ----
def paste_text(
    text: str,
    target_window: Optional[int],
    terminal_classes: Iterable[str],
    restore_clipboard: bool = True,
    run: Runner = _run,
    sleep: Callable[[float], None] = time.sleep,
) -> bool:
    """Put `text` into the clipboard, focus `target_window`, press the paste shortcut.

    If `restore_clipboard` is set, the previous text clipboard is put back afterwards.
    Returns True when the paste keystroke was sent.
    """
    if not text:
        return False
    previous = get_clipboard(run) if restore_clipboard else None
    if not set_clipboard(text, run):
        return False
    try:
        if target_window is not None:
            run(["xdotool", "windowactivate", "--sync", str(target_window)])
            sleep(0.15)
            classes = get_window_classes(target_window, run)
        else:
            classes = []
        keys = paste_keys(classes, terminal_classes)
        run(["xdotool", "key", "--clearmodifiers", keys])
        sleep(0.35)
    except Exception:
        log.exception("paste failed")
        return False
    finally:
        if previous is not None:
            set_clipboard(previous, run)
    return True
