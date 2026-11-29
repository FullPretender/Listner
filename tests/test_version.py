import re
import subprocess
import sys
from pathlib import Path

import listner

ROOT = Path(__file__).resolve().parent.parent


def test_version_is_semver():
    assert re.fullmatch(r"\d+\.\d+\.\d+", listner.__version__)


def test_version_string_dev_checkout(monkeypatch):
    monkeypatch.setattr(listner, "build_info", lambda: {})
    assert listner.version_string() == f"{listner.__version__} (dev)"


def test_version_string_with_build_info(monkeypatch):
    monkeypatch.setattr(listner, "build_info", lambda: {"commit": "abc1234", "dirty": False})
    assert listner.version_string() == f"{listner.__version__} (abc1234)"
    monkeypatch.setattr(listner, "build_info", lambda: {"commit": "abc1234", "dirty": True})
    assert listner.version_string().endswith("(abc1234+dirty)")


def test_cli_version_flag_works_without_display():
    out = subprocess.run(
        [sys.executable, str(ROOT / "main.py"), "--version"],
        capture_output=True,
        text=True,
        env={"PATH": "/usr/bin:/bin", "PYTHONPATH": str(ROOT)},
        timeout=60,
    )
    assert out.returncode == 0
    assert out.stdout.startswith(f"Listner {listner.__version__}")
