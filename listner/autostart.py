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


def exec_line(
    python: Optional[str] = None,
    main: Optional[str] = None,
    appimage: Optional[str] = None,
) -> str:
    """Command for the .desktop `Exec=`.

    Inside an AppImage the runtime sets $APPIMAGE (path of the .AppImage file); sys.executable would
    point into a temporary mount that disappears on exit, so the AppImage itself must be started.
    """
    appimage = appimage or os.environ.get("APPIMAGE")
    if appimage:
        return f'"{appimage}" --hidden'
    python = python or sys.executable
    main = main or str(Path(__file__).resolve().parent.parent / "main.py")
    return f'"{python}" "{main}" --hidden'


def set_enabled(
    enabled: bool,
    path: Optional[Path] = None,
    python: Optional[str] = None,
    main: Optional[str] = None,
    appimage: Optional[str] = None,
) -> None:
    path = path or autostart_path()
    if not enabled:
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Listner\n"
        "Comment=Голосовая диктовка\n"
        f"Exec={exec_line(python, main, appimage)}\n"
        "Terminal=false\n"
        "X-GNOME-Autostart-enabled=true\n",
        encoding="utf-8",
    )
