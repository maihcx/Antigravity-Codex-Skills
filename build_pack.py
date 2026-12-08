"""Export only installable skill files, never workspace memory or test artifacts."""
from pathlib import Path
import hashlib
import json
import shutil
import sys
import zipfile


ROOT = Path(__file__).resolve().parent


def build(output):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    paths = [ROOT / name for name in (
        "install_skills.py", "Install-Skills.ps1", "Install-Skills.cmd",
        "README.md", "README.vi.md", "CHANGELOG.md", "LICENSE",
        ".gitattributes", ".gitignore", "antigravity-codex-routing.md",
    )]
    paths += [path for path in (ROOT / "skills").rglob("*") if path.is_file() and path.suffix != ".pyc" and "__pycache__" not in path.parts]
    exported = []
    for path in sorted(paths):
        relative = path.relative_to(ROOT)
        destination = output / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        content = path.read_bytes()
        if path.suffix == ".ps1":
            content = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8-sig")
        elif path.suffix == ".cmd":
            content = path.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\n", "\r\n").encode("ascii")
        destination.write_bytes(content)
        exported.append(destination)
    checksums = "\n".join(hashlib.sha256(path.read_bytes()).hexdigest() + "  " + path.relative_to(output).as_posix() for path in exported) + "\n"
    checksum_file = output / "SHA256SUMS.txt"
    checksum_file.write_text(checksums, encoding="ascii")
    exported.append(checksum_file)
    archive = output.with_suffix(".zip")
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as package:
        for path in exported:
            package.write(path, arcname=output.name + "/" + path.relative_to(output).as_posix())
    with zipfile.ZipFile(archive) as package:
        assert package.testzip() is None
        assert all(".agent-bridge/" not in name and "reports/" not in name and "tests/" not in name for name in package.namelist())
    return {"folder": str(output), "archive": str(archive), "files": len(exported), "bytes": archive.stat().st_size,
            "sha256": hashlib.sha256(archive.read_bytes()).hexdigest()}


if __name__ == "__main__":
    print(json.dumps(build(sys.argv[1] if len(sys.argv) > 1 else Path.home() / "Downloads/Antigravity-Codex-Skills")))
