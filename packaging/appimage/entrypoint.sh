#! /bin/bash
# AppRun body for the Listner AppImage (python-appimage inlines this into AppRun).
# -I = isolated mode: ignore PYTHON* variables, user site-packages and, importantly, the current
# directory, so launching the AppImage from a source checkout never imports the checkout's code.
exec "${APPDIR}/opt/python3.12/bin/python3.12" -I -m listner "$@"
