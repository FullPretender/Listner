#!/usr/bin/env bash
# Show where you are: source version, released tags, builds in dist/, installed version.
set -uo pipefail

ROOT="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
cd "$ROOT"
TARGET="/opt/Listner.AppImage"

SRC_VERSION="$(sed -n 's/^__version__ = "\(.*\)".*/\1/p' listner/__init__.py | head -1)"
HEAD_SHORT="$(git rev-parse --short HEAD 2>/dev/null || echo '?')"
LATEST_TAG="$(git describe --tags --abbrev=0 --match 'v*' 2>/dev/null || true)"

INSTALLED=""
INSTALLED_LINE="not installed"
if [ -x "$TARGET" ]; then
  INSTALLED_LINE="$("$TARGET" --version 2>&1 | head -1)"
  INSTALLED="$(printf '%s' "$INSTALLED_LINE" | sed -n 's/^Listner \([0-9][0-9.]*\).*/\1/p')"
fi

echo "Installed ($TARGET): $INSTALLED_LINE"
echo "Source:    $SRC_VERSION at $HEAD_SHORT$([ -n "$(git status --porcelain 2>/dev/null)" ] && echo ' (uncommitted changes)')"
echo "Last tag:  ${LATEST_TAG:-none}"
echo

echo "Releases (git tags, newest first):"
git tag -l 'v*' --sort=-v:refname --format='%(refname:short)|%(creatordate:short)|%(subject)' | while IFS='|' read -r tag date subj; do
  mark=" "
  [ "${tag#v}" = "$INSTALLED" ] && mark="*"
  printf ' %s %-9s %s  %s\n' "$mark" "$tag" "$date" "$subj"
done
echo "   (* = installed)"
echo

echo "Builds in dist/:"
found=0
for f in $(ls dist/Listner-*-x86_64.AppImage 2>/dev/null | sort -V -r); do
  v="$(basename "$f" | sed -n 's/^Listner-\(.*\)-x86_64\.AppImage$/\1/p')"
  mark=" "; [ "$v" = "$INSTALLED" ] && mark="*"
  printf ' %s %-9s %s\n' "$mark" "$v" "$(du -h "$f" | cut -f1)"
  found=1
done
[ "$found" -eq 1 ] || echo "   (none)"
echo

if [ -n "$INSTALLED" ] && [ -n "$LATEST_TAG" ] && [ "$INSTALLED" != "${LATEST_TAG#v}" ]; then
  echo "Note: installed $INSTALLED differs from the latest release ${LATEST_TAG#v}."
elif [ -n "$INSTALLED" ]; then
  echo "Installed version matches the latest release."
fi
