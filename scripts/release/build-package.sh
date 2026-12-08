#!/usr/bin/env bash
# Build the installable skill-pack ZIP and its latest alias.
set -euo pipefail

VERSION="${1:-}"
if [[ ! "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[A-Za-z0-9.]+)?$ ]]; then
    echo "Usage: build-package.sh <version>" >&2
    exit 1
fi

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DIST_DIR="$REPO_ROOT/dist"
PACKAGE_DIR="$DIST_DIR/Antigravity-Codex-Skills"
LATEST_ZIP="$DIST_DIR/Antigravity-Codex-Skills.zip"
VERSIONED_ZIP="$DIST_DIR/Antigravity-Codex-Skills-v${VERSION}.zip"

mkdir -p "$DIST_DIR"
rm -rf "$PACKAGE_DIR"
rm -f "$LATEST_ZIP" "$VERSIONED_ZIP"

cd "$REPO_ROOT"
PYTHON=""
for candidate in python3 python py; do
    if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import sys' >/dev/null 2>&1; then
        PYTHON="$candidate"
        break
    fi
done
if [[ -z "$PYTHON" ]]; then
    echo "Error: a functional Python command is required." >&2
    exit 1
fi

"$PYTHON" -B build_pack.py "$PACKAGE_DIR"
cp -p "$LATEST_ZIP" "$VERSIONED_ZIP"

"$PYTHON" - "$VERSIONED_ZIP" <<'PY'
import sys
import zipfile

archive = sys.argv[1]
with zipfile.ZipFile(archive) as package:
    names = package.namelist()
    if "Antigravity-Codex-Skills/README.md" not in names:
        raise SystemExit("release ZIP is missing its package README")
    forbidden = ("/tests/", "/.github/", "/.git/", "/dist/")
    if any(any(token in ("/" + name) for token in forbidden) for name in names):
        raise SystemExit("release ZIP contains repository-only files")
    if any("\\" in name for name in names):
        raise SystemExit("release ZIP contains backslash entry names")
PY

if command -v sha256sum >/dev/null 2>&1; then
    SHA="$(sha256sum "$VERSIONED_ZIP" | awk '{print $1}')"
else
    SHA="$(shasum -a 256 "$VERSIONED_ZIP" | awk '{print $1}')"
fi
echo "Built: $VERSIONED_ZIP"
echo "Alias: $LATEST_ZIP"
echo "SHA256: $SHA"
