#!/usr/bin/env bash
# One command from "code changed" to "new version installed in /opt".
#
#   scripts/deploy.sh [patch|minor|major] [-m "what changed"] [--no-install]
#
#   patch (default)  fixes and small tweaks        0.2.0 -> 0.2.1
#   minor            new functionality             0.2.0 -> 0.3.0
#   major            incompatible changes          0.2.0 -> 1.0.0
#
# Steps: tests -> commit pending changes -> bump version + CHANGELOG -> release commit ->
#        build AppImage -> tag vX.Y.Z -> push + GitHub Release (AppImage) -> install into /opt.
# If the build fails, the release commit is undone and the version is unchanged.
set -euo pipefail

ROOT="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
cd "$ROOT"

say() { printf '\033[1;32m==>\033[0m %s\n' "$*"; }
die() { printf '\033[1;31merror:\033[0m %s\n' "$*" >&2; exit 1; }

BUMP="patch"
MSG=""
INSTALL=1
while [ $# -gt 0 ]; do
  case "$1" in
    patch|minor|major) BUMP="$1" ;;
    -m|--message) shift; [ $# -gt 0 ] || die "-m needs a message"; MSG="$1" ;;
    --no-install) INSTALL=0 ;;
    -h|--help) sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) die "unknown argument: $1 (see --help)" ;;
  esac
  shift
done

git rev-parse --git-dir >/dev/null 2>&1 || die "not a git repository"
PY="$ROOT/.venv/bin/python"
[ -x "$PY" ] || die ".venv is missing: python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt"

VERSION_FILE="listner/__init__.py"
current_version() { sed -n 's/^__version__ = "\(.*\)".*/\1/p' "$VERSION_FILE" | head -1; }
OLD="$(current_version)"
[ -n "$OLD" ] || die "cannot read __version__ from $VERSION_FILE"
PREV_TAG="$(git describe --tags --abbrev=0 --match 'v*' 2>/dev/null || true)"

# 1. Anything to release?
DIRTY="$(git status --porcelain)"
if [ -z "$DIRTY" ] && [ -n "$PREV_TAG" ] && [ -z "$(git log --oneline "$PREV_TAG"..HEAD)" ]; then
  die "nothing changed since $PREV_TAG"
fi

# 2. Tests first: a red build is never released
say "Running tests"
"$PY" -m pytest -q || die "tests failed, nothing was changed"

# 3. Commit pending work
if [ -n "$DIRTY" ]; then
  [ -n "$MSG" ] || MSG="Update"
  git add -A
  git commit -q -m "$MSG"
  say "Committed changes: $MSG"
fi

# 4. New version number
IFS=. read -r MA MI PA <<<"$OLD"
case "$BUMP" in
  patch) PA=$((PA + 1)) ;;
  minor) MI=$((MI + 1)); PA=0 ;;
  major) MA=$((MA + 1)); MI=0; PA=0 ;;
esac
NEW="$MA.$MI.$PA"
git rev-parse -q --verify "refs/tags/v$NEW" >/dev/null && die "tag v$NEW already exists"
say "Version $OLD -> $NEW ($BUMP)"

# 5. Version + changelog + release commit
sed -i "s/^__version__ = \".*\"/__version__ = \"$NEW\"/" "$VERSION_FILE"

RANGE="HEAD"
[ -n "$PREV_TAG" ] && RANGE="$PREV_TAG..HEAD"
NOTES="$(git log --pretty='- %s' "$RANGE" | grep -v '^- Release v' || true)"
[ -n "$NOTES" ] || NOTES="- ${MSG:-Update}"
NOTES="$NOTES" NEW="$NEW" DATE="$(date +%Y-%m-%d)" "$PY" - <<'PYEOF'
import os, re
path = "CHANGELOG.md"
text = open(path, encoding="utf-8").read()
section = "## {} - {}\n\n{}\n\n".format(os.environ["NEW"], os.environ["DATE"], os.environ["NOTES"])
m = re.search(r"^## ", text, re.M)
text = text[: m.start()] + section + text[m.start():] if m else text.rstrip() + "\n\n" + section
open(path, "w", encoding="utf-8").write(text)
PYEOF

git add "$VERSION_FILE" CHANGELOG.md
git commit -q -m "Release v$NEW"

undo_release() {
  git reset -q --hard HEAD~1
  echo "Release commit undone, version is still $OLD." >&2
}

# 6. Build (the AppImage records the release commit hash)
if ! scripts/build_appimage.sh; then
  undo_release
  die "build failed"
fi

# 7. Tag only after a successful build
git tag -a "v$NEW" -m "Listner $NEW"
say "Tagged v$NEW"

# 8. Push and publish AppImage to GitHub Releases (stable + versioned asset names)
APPIMAGE="$ROOT/dist/Listner-$NEW-x86_64.AppImage"
STABLE="$ROOT/dist/Listner-x86_64.AppImage"
SUMFILE="$ROOT/dist/Listner-$NEW-x86_64.AppImage.sha256"
if git remote get-url origin >/dev/null 2>&1; then
  if command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1; then
    say "Pushing to origin and creating GitHub Release v$NEW"
    git push origin HEAD "v$NEW"
    cp -f "$APPIMAGE" "$STABLE"
    sha256sum "$APPIMAGE" > "$SUMFILE"
    REL_NOTES="$(mktemp)"
    {
      echo "## Listner $NEW"
      echo
      echo "Скачайте **Listner-x86_64.AppImage** (или версионный файл) из Assets."
      echo
      echo "Системные пакеты (Ubuntu/Debian): \`sudo apt install xdotool xclip libportaudio2 libxcb-cursor0\`"
      echo
      echo '```bash'
      echo "curl -L -o Listner.AppImage \\"
      echo "  https://github.com/FullPretender/Listner/releases/latest/download/Listner-x86_64.AppImage"
      echo "chmod +x Listner.AppImage && ./Listner.AppImage"
      echo '```'
      echo
      echo "### Changelog"
      echo
      # section for this version until the next ## heading
      awk -v ver="$NEW" '
        $0 ~ "^## " ver " " {p=1; next}
        p && /^## / {exit}
        p {print}
      ' CHANGELOG.md
    } > "$REL_NOTES"
    if gh release view "v$NEW" >/dev/null 2>&1; then
      gh release upload "v$NEW" "$APPIMAGE" "$STABLE" "$SUMFILE" --clobber
    else
      gh release create "v$NEW" "$APPIMAGE" "$STABLE" "$SUMFILE" \
        --title "Listner $NEW" \
        --notes-file "$REL_NOTES"
    fi
    rm -f "$REL_NOTES"
    say "GitHub Release: https://github.com/FullPretender/Listner/releases/tag/v$NEW"
  else
    echo "gh is not available or not logged in; skipped GitHub Release." >&2
    echo "Push manually:  git push origin HEAD v$NEW" >&2
  fi
else
  echo "No git remote 'origin'; skipped push / GitHub Release." >&2
fi

# 9. Install
if [ "$INSTALL" -eq 1 ]; then
  if scripts/install.sh "$NEW"; then
    say "Deployed Listner $NEW"
  else
    status=$?
    echo >&2
    echo "Listner $NEW is built (dist/Listner-$NEW-x86_64.AppImage) and tagged, but not installed." >&2
    echo "Finish with:  scripts/install.sh $NEW" >&2
    exit "$status"
  fi
else
  say "Built Listner $NEW (not installed: --no-install). Install with: scripts/install.sh $NEW"
fi
