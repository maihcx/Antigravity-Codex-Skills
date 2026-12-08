import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
import zipfile


ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("skill_pack_builder", ROOT / "build_pack.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


class BuildPackTests(unittest.TestCase):
    def test_package_checksums_and_install_from_extracted_archive(self):
        with tempfile.TemporaryDirectory(prefix="skill-pack-build-") as directory:
            root = Path(directory).resolve()
            result = builder.build(root / "export" / "Antigravity-Codex-Skills")
            archive = Path(result["archive"])
            self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(), result["sha256"])
            with zipfile.ZipFile(archive) as package:
                self.assertIsNone(package.testzip())
                for name in package.namelist():
                    self.assertFalse(set(Path(name).parts) & {
                        "..", ".git", ".github", "tests", "reports", ".agent-bridge", "__pycache__",
                    }, name)
                package.extractall(root / "unpacked")
            unpacked = root / "unpacked" / "Antigravity-Codex-Skills"
            for name in ("README.md", "README.vi.md", "Install-Skills.cmd", "Install-Skills.ps1"):
                self.assertEqual((unpacked / name).is_file(), True, name)
            listed = set()
            for line in (unpacked / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines():
                digest, relative = line.split("  ", 1)
                self.assertEqual(hashlib.sha256((unpacked / relative).read_bytes()).hexdigest(), digest)
                listed.add(relative)
            self.assertEqual(listed, {
                path.relative_to(unpacked).as_posix() for path in unpacked.rglob("*")
                if path.is_file() and path.name != "SHA256SUMS.txt"
            })
            spec = importlib.util.spec_from_file_location("exported_skill_installer", unpacked / "install_skills.py")
            installer = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(installer)
            installed = installer.install(root / "antigravity", root / "codex", root / "rules")
            self.assertEqual(len(installed["installed_skills"]), 4)
            for agent in ("antigravity", "codex"):
                for name in installed["installed_skills"]:
                    self.assertTrue((root / agent / name / "SKILL.md").is_file())
            self.assertTrue((root / "rules/antigravity-codex-routing.md").is_file())


if __name__ == "__main__":
    unittest.main(verbosity=2)
