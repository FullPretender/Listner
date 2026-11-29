#!/usr/bin/env bash
# Install an older version again.
#
#   scripts/rollback.sh [VERSION]     # default: the release just before the installed one
#
# Uses the build from dist/ if present; otherwise rebuilds from the git tag vVERSION in a temporary
# worktree. The source tree and tags are not touched: after a rollback you can keep developing and
# the next deploy continues from the current __version__.
set -euo pipefail

ROOT="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
cd "$ROOT"
TARGET="/opt/Listner.AppImage"

say() { printf '\033[1;32m==>\033[0m %s\n' "$*"; }
die() { printf '\033[1;31merror:\033[0m %s\n' "$*" >&2; exit 1; }

VERSION="${1:-}"
VERSION="${VERSION#v}"

if [ -z "$VERSION" ]; then
  [ -x "$TARGET" ] || die "nothing installed at $TARGET; pass a version explicitly"
  INSTALLED="$("$TARGET" --version 2>&1 | head -1 | sed -n 's/^Listner \([0-9][0-9.]*\).*/\1/p')"
  [ -n "$INSTALLED" ] || die "cannot determine the installed version"
  VERSION="$(git tag -l 'v*' --sort=-v:refname | sed 's/^v//' | awk -v cur="$INSTALLED" 'found { print; exit } $0 == cur { found = 1 }')"
  [ -n "$VERSION" ] || die "no release older than $INSTALLED"
  say "Installed is $INSTALLED, rolling back to $VERSION"
fi

git rev-parse -q --verify "refs/tags/v$VERSION" >/dev/null || die "no tag v$VERSION (see scripts/versions.sh)"
BUILD="dist/Listner-$VERSION-x86_64.AppImage"

if [ ! -f "$BUILD" ]; then
  say "No build for $VERSION in dist/, rebuilding from tag v$VERSION"
  WT="$ROOT/build/worktree-v$VERSION"
  rm -rf "$WT"
  mkdir -p "$ROOT/build"
  git worktree prune
  git worktree add -q --detach "$WT" "v$VERSION"
  cleanup() { git worktree remove --force "$WT" 2>/dev/null || rm -rf "$WT"; git worktree prune; }
  trap cleanup EXIT
  scripts/build_appimage.sh "$WT"
fi

scripts/install.sh "$VERSION"
