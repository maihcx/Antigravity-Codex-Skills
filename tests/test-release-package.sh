#!/usr/bin/env bash
# Verify the portable release package on Linux/macOS.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

fail() {
    printf 'FAIL: %s\n' "$1" >&2
    exit 1
}

for path in README.md README.vi.md CHANGELOG.md LICENSE build_pack.py install_skills.py Install-Skills.ps1 Install-Skills.cmd antigravity-codex-routing.md; do
    [[ -f "$REPO_ROOT/$path" ]] || fail "missing required source file: $path"
done
for skill in antigravity-codex-orchestrator antigravity-codex-verifier antigravity-codex-memory antigravity-codex-desktop-test; do
    [[ -f "$REPO_ROOT/skills/$skill/SKILL.md" ]] || fail "missing skill: $skill"
done

VERSION="$(python3 - "$REPO_ROOT/CHANGELOG.md" <<'PY'
import re
import sys
text = open(sys.argv[1], encoding="utf-8").read()
match = re.search(r"(?m)^##\s*\[(\d+\.\d+\.\d+(?:-[A-Za-z0-9.]+)?)\]", text)
if not match:
    raise SystemExit("CHANGELOG.md has no released semver section")
print(match.group(1))
PY
)"

bash "$REPO_ROOT/scripts/release/build-package.sh" "$VERSION" >/dev/null
VERSIONED="$REPO_ROOT/dist/Antigravity-Codex-Skills-v${VERSION}.zip"
LATEST="$REPO_ROOT/dist/Antigravity-Codex-Skills.zip"
[[ -f "$VERSIONED" ]] || fail "versioned ZIP was not created"
[[ -f "$LATEST" ]] || fail "latest ZIP alias was not created"
cmp -s "$VERSIONED" "$LATEST" || fail "versioned ZIP and latest alias differ"

python3 - "$VERSIONED" <<'PY'
import sys
import zipfile

archive = sys.argv[1]
with zipfile.ZipFile(archive) as package:
    names = package.namelist()
    required = {
        "README.md", "README.vi.md", "LICENSE", "install_skills.py",
        "Install-Skills.ps1", "Install-Skills.cmd", "SHA256SUMS.txt",
    }
    root = "Antigravity-Codex-Skills/"
    missing = [root + name for name in required if root + name not in names]
    if missing:
        raise SystemExit("missing ZIP entries: " + ", ".join(missing))
    if any("\\" in name for name in names):
        raise SystemExit("ZIP contains backslash entry names")
    if any(any(token in ("/" + name) for token in ("/tests/", "/.github/", "/.git/", "/dist/")) for name in names):
        raise SystemExit("ZIP contains repository-only entries")
PY

echo "test-release-package-ok"
