"""Install this local skill pack to Antigravity App and Codex; no network access."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile


ROOT = Path(__file__).resolve().parent
NAMES = ("antigravity-codex-orchestrator", "antigravity-codex-verifier", "antigravity-codex-memory",
         "antigravity-codex-desktop-test")
MARKER = ".antigravity-codex-skill-pack.json"


def atomic(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name + ".", delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(content)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def reject_links(path):
    current = path.absolute()
    while current != current.parent:
        if current.is_symlink() or (current.exists() and os.name == "nt" and current.stat().st_file_attributes & 0x400):
            raise ValueError("Target includes a symlink/junction; choose a real directory: " + str(path))
        current = current.parent


def install(antigravity_dir, codex_dir, rules_dir=None, source=ROOT, names=None):
    names = tuple(dict.fromkeys(NAMES if names is None else names))
    if not names or any(name not in NAMES for name in names):
        raise ValueError("Choose at least one known skill from: " + ", ".join(NAMES))
    targets = [Path(antigravity_dir).absolute(), Path(codex_dir).absolute()]
    planned = []
    for target_root in targets:
        reject_links(target_root)
        for name in names:
            source_dir = source / "skills" / name
            target_dir = target_root / name
            reject_links(target_dir)
            files = {p.relative_to(source_dir).as_posix(): p.read_bytes() for p in source_dir.rglob("*")
                     if p.is_file() and p.suffix != ".pyc" and "__pycache__" not in p.parts}
            if "SKILL.md" not in files:
                raise ValueError("Missing skill source: " + name)
            owned = False
            reject_links(target_dir / MARKER)
            if (target_dir / MARKER).is_file():
                owned = json.loads((target_dir / MARKER).read_text(encoding="utf-8"))["product"] == "antigravity-codex-skills"
            for relative, content in files.items():
                destination = target_dir / relative
                reject_links(destination)
                if destination.is_file() and destination.read_bytes() != content and not owned:
                    raise ValueError("An unmanaged skill file would be overwritten: " + str(destination))
                planned.append((destination, content))
            manifest = {"product": "antigravity-codex-skills", "schema": 1,
                        "files": {key: hashlib.sha256(value).hexdigest() for key, value in files.items()}}
            planned.append((target_dir / MARKER, (json.dumps(manifest, indent=2) + "\n").encode()))
    if rules_dir:
        destination = Path(rules_dir).absolute() / "antigravity-codex-routing.md"
        reject_links(destination)
        content = (source / "antigravity-codex-routing.md").read_bytes()
        if destination.is_file() and destination.read_bytes() != content and b"# Antigravity \xe2\x86\x92 Codex" not in destination.read_bytes():
            raise ValueError("An unrelated routing rule already exists: " + str(destination))
        planned.append((destination, content))
    # Preflight all targets before writing; keep existing user-edited files as backups.
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    changed, backups = [], []
    for path, content in planned:
        if path.is_file():
            previous = path.read_bytes()
            if previous == content:
                continue
            backup = path.with_name(path.name + ".backup-" + stamp)
            atomic(backup, previous)
            backups.append(str(backup))
        atomic(path, content)
        changed.append(str(path))
    return {"installed_skills": list(names), "antigravity_dir": str(targets[0]), "codex_dir": str(targets[1]),
            "routing_rule": str(Path(rules_dir).absolute() / "antigravity-codex-routing.md") if rules_dir else None,
            "changed_files": len(changed), "backups": backups,
            "next_step": "Reload Antigravity skills/rules or restart the app; start a new Codex turn to discover new skills."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--antigravity-dir", default=str(Path.home() / ".gemini/config/skills"))
    parser.add_argument("--codex-dir", default=str(Path.home() / ".codex/skills"))
    parser.add_argument("--rules-dir", default=str(Path.home() / ".gemini/config/rules"))
    parser.add_argument("--no-routing", action="store_true")
    parser.add_argument("--skill", action="append", choices=NAMES, help="Install only this skill; repeat to select several.")
    args = parser.parse_args()
    try:
        print(json.dumps(install(args.antigravity_dir, args.codex_dir, None if args.no_routing else args.rules_dir,
                                 names=args.skill), ensure_ascii=True))
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, str(error) + "\n")
