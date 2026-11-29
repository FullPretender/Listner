from listner import autostart


def test_enable_and_disable(tmp_path, monkeypatch):
    monkeypatch.delenv("APPIMAGE", raising=False)
    path = tmp_path / "autostart" / "listner.desktop"
    assert not autostart.is_enabled(path)
    autostart.set_enabled(True, path, python="/venv/bin/python", main="/proj/main.py")
    assert autostart.is_enabled(path)
    text = path.read_text(encoding="utf-8")
    assert 'Exec="/venv/bin/python" "/proj/main.py" --hidden' in text
    assert "Type=Application" in text
    autostart.set_enabled(False, path)
    assert not autostart.is_enabled(path)
    autostart.set_enabled(False, path)  # idempotent


def test_appimage_env_takes_precedence(tmp_path, monkeypatch):
    monkeypatch.setenv("APPIMAGE", "/opt/Listner.AppImage")
    path = tmp_path / "listner.desktop"
    autostart.set_enabled(True, path, python="/tmp/.mount_x/python", main="/tmp/.mount_x/main.py")
    text = path.read_text(encoding="utf-8")
    assert 'Exec="/opt/Listner.AppImage" --hidden' in text
    assert ".mount_x" not in text


def test_explicit_appimage_argument(monkeypatch):
    monkeypatch.delenv("APPIMAGE", raising=False)
    assert autostart.exec_line(appimage="/opt/L.AppImage") == '"/opt/L.AppImage" --hidden'
