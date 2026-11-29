"""GUI wiring smoke tests (offscreen Qt, no model, no microphone)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication

from listner.config import Config
from listner.engine import Engine
from listner.state import State
from listner.ui.icons import all_icons
from listner.ui.main_window import MainWindow
from listner.ui.settings import SettingsDialog


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def test_icons_for_every_state(qapp):
    icons = all_icons()
    assert set(icons) == set(State)
    assert all(not i.isNull() for i in icons.values())


def test_idle_icon_is_green(qapp):
    img = all_icons()[State.IDLE].pixmap(64, 64).toImage()
    c = img.pixelColor(10, 32)  # disc area left of the microphone
    assert c.green() > c.red() and c.green() > c.blue()


def test_window_appends_text_and_history(qapp):
    cfg = Config()
    engine = Engine(cfg, lambda: set())
    win = MainWindow(engine, cfg, tray_available=False)
    win.append_text("Привет")
    win.append_text("мир")
    assert win.text.toPlainText() == "Привет мир"
    assert win.history_box.count() == 3  # placeholder + 2
    cfg.append_separator = "\n"
    win.append_text("новая строка")
    assert win.text.toPlainText().endswith("\nновая строка")
    win.text.clear()
    assert win.counter.text() == "0 симв."


def test_window_reflects_state(qapp):
    cfg = Config()
    engine = Engine(cfg, lambda: set())
    win = MainWindow(engine, cfg, tray_available=False)
    assert not win.record_btn.isEnabled()  # model loading
    engine.sm.model_ready()
    qapp.processEvents()
    assert win.record_btn.isEnabled()
    assert win.status.text() == "Готово"
    engine.sm.start_recording()
    qapp.processEvents()
    assert win.record_btn.text().startswith("■")
    assert not win.cancel_btn.isHidden()


def test_engine_ignores_start_while_loading(qapp):
    cfg = Config()
    engine = Engine(cfg, lambda: set())
    notices = []
    engine.notice.connect(notices.append)
    assert not engine.start_recording("ui")
    assert notices and "загружается" in notices[0]
    assert engine.state == State.LOADING


def test_settings_dialog_roundtrip(qapp):
    cfg = Config()
    cfg.hotkey_mode = "hold"
    dlg = SettingsDialog(cfg, lambda cb: None, lambda: None)
    out = dlg.result_config()
    assert out.hotkey_mode == "hold"
    dlg.mode.setCurrentIndex(0)
    dlg.auto_copy.setChecked(True)
    dlg.separator.setCurrentIndex(1)
    out = dlg.result_config()
    assert out.hotkey_mode == "toggle" and out.auto_copy and out.append_separator == "\n"
    assert cfg.hotkey_mode == "hold"  # original untouched until applied
