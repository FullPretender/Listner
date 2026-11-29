from listner import autostart


def test_enable_and_disable(tmp_path):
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
