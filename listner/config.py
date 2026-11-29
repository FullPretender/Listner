"""Application settings stored in ~/.config/listner/config.json."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Optional

DEFAULT_TERMINAL_CLASSES = [
    "gnome-terminal",
    "xfce4-terminal",
    "kitty",
    "alacritty",
    "konsole",
    "tilix",
    "xterm",
    "terminator",
    "wezterm",
    "urxvt",
    "st-256color",
    "mate-terminal",
    "lxterminal",
    "qterminal",
    "foot",
]

HOTKEY_MODES = ("toggle", "hold")


def config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "listner"


def default_config_path() -> Path:
    return config_dir() / "config.json"


@dataclass
class Config:
    # Hotkey
    hotkey: str = "ctrl+alt+space"
    hotkey_mode: str = "toggle"  # "toggle" | "hold"

    # Output behaviour
    auto_paste: bool = True  # paste into the previously active window (hotkey / tray starts)
    auto_copy: bool = False  # keep the result in the clipboard
    restore_clipboard: bool = True  # restore the old clipboard after pasting (if auto_copy is off)
    append_separator: str = " "  # between consecutive results in the text field

    # Window / system
    always_on_top: bool = True
    autostart: bool = False
    sounds: bool = True
    input_device: Optional[str] = None  # None = system default

    # Recording limits
    max_record_seconds: int = 600
    min_record_seconds: float = 0.4
    min_peak: float = 0.008

    # Whisper
    model: str = "small"
    language: str = "ru"
    beam_size: int = 5
    cpu_threads: int = 4
    initial_prompt: str = "Привет! Это диктовка на русском языке, с запятыми и точками."

    # Misc
    history_size: int = 20
    terminal_classes: list = field(default_factory=lambda: list(DEFAULT_TERMINAL_CLASSES))

    def validate(self) -> "Config":
        if self.hotkey_mode not in HOTKEY_MODES:
            self.hotkey_mode = "toggle"
        self.max_record_seconds = max(5, int(self.max_record_seconds))
        self.min_record_seconds = max(0.0, float(self.min_record_seconds))
        self.beam_size = max(1, int(self.beam_size))
        self.cpu_threads = max(1, int(self.cpu_threads))
        self.history_size = max(1, int(self.history_size))
        if not self.hotkey:
            self.hotkey = "ctrl+alt+space"
        return self

    # ---- persistence ----
    @classmethod
    def load(cls, path: Optional[Path] = None) -> "Config":
        path = Path(path) if path else default_config_path()
        cfg = cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cfg.validate()
        if isinstance(data, dict):
            known = {f.name for f in fields(cls)}
            for key, value in data.items():
                if key in known:
                    setattr(cfg, key, value)
        return cfg.validate()

    def save(self, path: Optional[Path] = None) -> None:
        path = Path(path) if path else default_config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8"
        )
        os.replace(tmp, path)
