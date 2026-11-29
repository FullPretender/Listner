"""Command line entry point (used by main.py, `python -m listner` and the AppImage)."""

import argparse
import logging
import logging.handlers
import signal
import sys

from . import version_string


def setup_logging() -> None:
    from .config import config_dir

    handlers = [logging.StreamHandler()]
    try:
        config_dir().mkdir(parents=True, exist_ok=True)
        handlers.append(
            logging.handlers.RotatingFileHandler(
                config_dir() / "listner.log", maxBytes=500_000, backupCount=2, encoding="utf-8"
            )
        )
    except OSError:
        pass
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
    )


def run() -> int:
    parser = argparse.ArgumentParser(description="Listner - голосовая диктовка")
    parser.add_argument("--hidden", action="store_true", help="start minimised to the tray")
    parser.add_argument("--version", action="version", version=f"Listner {version_string()}")
    args = parser.parse_args()

    # Heavy imports only after argument parsing so that --version works without a display.
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from .app import ListnerApp
    from .config import Config
    from .single import SingleInstance

    setup_logging()
    logging.info("Listner %s starting", version_string())
    app = QApplication(sys.argv)
    app.setApplicationName("Listner")
    app.setQuitOnLastWindowClosed(False)

    single = SingleInstance()
    if not single.acquire():
        logging.info("Listner is already running; asked it to show its window")
        return 0

    listner = ListnerApp(Config.load())
    single.showRequested.connect(listner.show_window)
    listner.start(show_window=not args.hidden)

    # Let Ctrl+C in a terminal stop the app cleanly.
    signal.signal(signal.SIGINT, lambda *_: listner.quit())
    keepalive = QTimer()
    keepalive.start(250)
    keepalive.timeout.connect(lambda: None)

    return app.exec()

