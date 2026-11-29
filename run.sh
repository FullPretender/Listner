#!/usr/bin/env bash
# Start Listner with the project's virtualenv (pass --hidden to start in the tray).
cd "$(dirname "$(readlink -f "$0")")" || exit 1
exec .venv/bin/python main.py "$@"
