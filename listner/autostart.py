"""Autostart via ~/.config/autostart/listner.desktop."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional


def autostart_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "autostart" / "listner.desktop"


def is_enabled(path: Optional[Path] = None) -> bool:
    return (path or autostart_path()).exists()


def set_enabled(enabled: bool, path: Optional[Path] = None, python: Optional[str] = None, main: Optional[str] = None) -> None:
    path = path or autostart_path()
    if not enabled:
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        return
    python = python or sys.executable
    main = main or str(Path(__file__).resolve().parent.parent / "main.py")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Listner\n"
        "Comment=Голосовая диктовка\n"
        f'Exec="{python}" "{main}" --hidden\n'
        "Terminal=false\n"
        "X-GNOME-Autostart-enabled=true\n",
        encoding="utf-8",
    )
