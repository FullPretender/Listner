from types import SimpleNamespace

from listner.config import DEFAULT_TERMINAL_CLASSES
from listner import paste


def fake_runner(log, outputs=None):
    outputs = outputs or {}

    def run(cmd, input_bytes=None, timeout=3.0):
        log.append((list(cmd), input_bytes))
        key = " ".join(cmd)
        out = outputs.get(key, b"")
        return SimpleNamespace(stdout=out, returncode=0)

    return run


def test_terminal_detection():
    assert paste.is_terminal_class(["gnome-terminal-server", "gnome-terminal"], DEFAULT_TERMINAL_CLASSES)
    assert paste.is_terminal_class(["kitty"], DEFAULT_TERMINAL_CLASSES)
    assert not paste.is_terminal_class(["cursor", "cursor"], DEFAULT_TERMINAL_CLASSES)
    assert not paste.is_terminal_class(["firefox", "navigator"], DEFAULT_TERMINAL_CLASSES)
    assert not paste.is_terminal_class([], DEFAULT_TERMINAL_CLASSES)


def test_paste_keys():
    assert paste.paste_keys(["xterm"], DEFAULT_TERMINAL_CLASSES) == "ctrl+shift+v"
    assert paste.paste_keys(["xed"], DEFAULT_TERMINAL_CLASSES) == "ctrl+v"


def test_get_window_classes_parses_xprop():
    log = []
    run = fake_runner(log, {"xprop -id 5 WM_CLASS": b'WM_CLASS(STRING) = "gnome-terminal-server", "Gnome-terminal"\n'})
    assert paste.get_window_classes(5, run) == ["gnome-terminal-server", "gnome-terminal"]


def test_get_active_window():
    run = fake_runner([], {"xdotool getactivewindow": b"79691780\n"})
    assert paste.get_active_window(run) == 79691780


def test_paste_sequence_with_restore():
    log = []
    run = fake_runner(
        log,
        {
            "xclip -selection clipboard -o": b"old clipboard",
            "xprop -id 42 WM_CLASS": b'WM_CLASS(STRING) = "xed", "Xed"\n',
        },
    )
    ok = paste.paste_text("новый текст", 42, DEFAULT_TERMINAL_CLASSES, True, run, sleep=lambda s: None)
    assert ok
    cmds = [" ".join(c) for c, _ in log]
    assert "xdotool windowactivate --sync 42" in cmds
    assert "xdotool key --clearmodifiers ctrl+v" in cmds
    sets = [inp for c, inp in log if c[:2] == ["xclip", "-selection"] and "-i" in c]
    assert sets == ["новый текст".encode(), b"old clipboard"]  # restored at the end


def test_paste_in_terminal_uses_shift():
    log = []
    run = fake_runner(log, {"xprop -id 7 WM_CLASS": b'WM_CLASS(STRING) = "xterm", "XTerm"\n'})
    paste.paste_text("x", 7, DEFAULT_TERMINAL_CLASSES, False, run, sleep=lambda s: None)
    assert "xdotool key --clearmodifiers ctrl+shift+v" in [" ".join(c) for c, _ in log]


def test_no_restore_when_disabled():
    log = []
    run = fake_runner(log)
    paste.paste_text("abc", None, DEFAULT_TERMINAL_CLASSES, False, run, sleep=lambda s: None)
    sets = [inp for c, inp in log if "-i" in c]
    assert sets == [b"abc"]


def test_empty_text_is_noop():
    log = []
    assert not paste.paste_text("", 1, DEFAULT_TERMINAL_CLASSES, True, fake_runner(log))
    assert log == []
