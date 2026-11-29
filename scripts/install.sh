#!/usr/bin/env bash
# Install a built AppImage into /opt and register the menu entry.
#
#   scripts/install.sh [VERSION]      # default: the newest build in dist/
#
# Only the copy into /opt needs root (sudo, or pkexec if no terminal). If no way to get privileges
# exists, nothing is changed and the exact command to run is printed (exit code 2).
set -euo pipefail

ROOT="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
DIST="$ROOT/dist"
TARGET="/opt/Listner.AppImage"
ICON_SRC="$ROOT/packaging/icon/listner-256.png"
ICON_DST="$HOME/.local/share/icons/listner.png"
DESKTOP_DST="$HOME/.local/share/applications/listner.desktop"
AUTOSTART="${XDG_CONFIG_HOME:-$HOME/.config}/autostart/listner.desktop"

say() { printf '\033[1;32m==>\033[0m %s\n' "$*"; }
die() { printf '\033[1;31merror:\033[0m %s\n' "$*" >&2; exit 1; }

if [ $# -ge 1 ]; then
  SRC="$DIST/Listner-$1-x86_64.AppImage"
  [ -f "$SRC" ] || die "no build for version $1 in dist/ (try scripts/rollback.sh $1, it can rebuild from the tag)"
else
  SRC="$(ls "$DIST"/Listner-*-x86_64.AppImage 2>/dev/null | sort -V | tail -1 || true)"
  [ -n "$SRC" ] || die "dist/ has no AppImage; run scripts/build_appimage.sh first"
fi

VERSION_LINE="$("$SRC" --version 2>&1 | head -1)" || die "$SRC does not run"
say "Installing $VERSION_LINE ($(basename "$SRC")) -> $TARGET"

# --- the one privileged step ---------------------------------------------------------------
run_privileged() {
  if [ "$(id -u)" -eq 0 ]; then
    "$@"
  elif sudo -n true 2>/dev/null; then
    sudo "$@"
  elif [ -t 0 ] && [ -t 1 ]; then
    sudo "$@"
  elif command -v pkexec >/dev/null 2>&1; then
    pkexec "$(command -v "$1")" "${@:2}"
  else
    return 127
  fi
}

if ! run_privileged install -m 0755 "$SRC" "$TARGET"; then
  echo >&2
  echo "Could not obtain root privileges. Run this in your own terminal:" >&2
  echo "  sudo install -m 0755 \"$SRC\" \"$TARGET\" && \"$ROOT/scripts/install.sh\"" >&2
  exit 2
fi

# --- user-level integration (no root) --------------------------------------------------------
mkdir -p "$(dirname "$ICON_DST")" "$(dirname "$DESKTOP_DST")"
cp -f "$ICON_SRC" "$ICON_DST"

cat > "$DESKTOP_DST" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Listner
GenericName=Voice dictation
GenericName[ru]=Голосовая диктовка
Comment=Local voice dictation (faster-whisper)
Comment[ru]=Локальная голосовая диктовка (faster-whisper)
Exec=$TARGET
Icon=$ICON_DST
Terminal=false
Categories=AudioVideo;Audio;Utility;
Keywords=dictation;speech;voice;microphone;whisper;диктовка;голос;
StartupWMClass=Listner
EOF

if command -v desktop-file-validate >/dev/null 2>&1; then
  desktop-file-validate "$DESKTOP_DST" || echo "warning: desktop-file-validate reported issues" >&2
fi
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$(dirname "$DESKTOP_DST")" 2>/dev/null || true
fi

# An autostart entry created by a source checkout points at the wrong command: repoint it.
if [ -f "$AUTOSTART" ]; then
  sed -i "s|^Exec=.*|Exec=\"$TARGET\" --hidden|" "$AUTOSTART"
fi

say "Installed: $("$TARGET" --version 2>&1 | head -1)"
echo "Menu entry: $DESKTOP_DST"
if pgrep -f 'Listner.*AppImage|python3.12 -I -m listner|main.py --hidden' >/dev/null 2>&1; then
  echo "Listner is running: quit it from the tray menu and start it again to use the new version."
fi
