import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from install_skills import install, NAMES, MARKER


class InstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="bridge-skill-install-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve() / "đường dẫn [skills]"
        self.root.mkdir()
        self.antigravity = self.root / "antigravity"
        self.codex = self.root / "codex"
        self.rules = self.root / "rules"

    def test_installs_all_skills_both_agents_and_routing_idempotently(self):
        self.codex.mkdir()
        unrelated = self.codex / "unrelated.txt"
        unrelated.write_text("keep")
        first = install(self.antigravity, self.codex, self.rules)
        self.assertGreater(first["changed_files"], 0)
        for target in (self.antigravity, self.codex):
            for name in NAMES:
                self.assertTrue((target / name / "SKILL.md").is_file())
                self.assertTrue((target / name / MARKER).is_file())
        self.assertTrue((self.rules / "antigravity-codex-routing.md").is_file())
        second = install(self.antigravity, self.codex, self.rules)
        self.assertEqual(second["changed_files"], 0)
        self.assertEqual(unrelated.read_text(), "keep")

    def test_selected_desktop_skill_preserves_other_skills_and_rules(self):
        existing = self.codex / "antigravity-codex-orchestrator" / "SKILL.md"
        existing.parent.mkdir(parents=True)
        existing.write_text("existing local skill")
        self.rules.mkdir()
        rule = self.rules / "antigravity-codex-routing.md"
        rule.write_text("existing routing")
        selected = ("antigravity-codex-desktop-test",)
        result = install(self.antigravity, self.codex, names=selected)
        self.assertEqual(result["installed_skills"], list(selected))
        for target in (self.antigravity, self.codex):
            self.assertTrue((target / selected[0] / "assets/desktop-test-report.md").is_file())
        self.assertFalse((self.antigravity / NAMES[0]).exists())
        self.assertEqual(existing.read_text(), "existing local skill")
        self.assertEqual(rule.read_text(), "existing routing")
        self.assertEqual(install(self.antigravity, self.codex, names=selected)["changed_files"], 0)

    def test_unknown_skill_is_rejected_before_writing(self):
        with self.assertRaisesRegex(ValueError, "known skill"):
            install(self.antigravity, self.codex, names=("../unknown",))
        self.assertFalse(self.antigravity.exists())
        self.assertFalse(self.codex.exists())

    def test_unmanaged_conflict_changes_no_other_targets(self):
        target = self.codex / NAMES[0]
        target.mkdir(parents=True)
        (target / "SKILL.md").write_text("Existing skill")
        with self.assertRaisesRegex(ValueError, "unmanaged"):
            install(self.antigravity, self.codex, self.rules)
        self.assertFalse(self.antigravity.exists())
        self.assertEqual((target / "SKILL.md").read_text(), "Existing skill")

    def test_upgrade_saves_modified_skill_backup(self):
        install(self.antigravity, self.codex, self.rules)
        target = self.codex / NAMES[0] / "SKILL.md"
        target.write_text("user modified skill", encoding="utf-8")
        result = install(self.antigravity, self.codex, self.rules)
        backup = next(Path(path) for path in result["backups"] if Path(path).name.startswith("SKILL.md.backup"))
        self.assertEqual(backup.read_text(), "user modified skill")
        self.assertIn("name: antigravity-codex-orchestrator", target.read_text(encoding="utf-8"))

    def test_no_routing_does_not_modify_existing_rules(self):
        self.rules.mkdir()
        rule = self.rules / "antigravity-codex-routing.md"
        rule.write_text("keep")
        install(self.antigravity, self.codex)
        self.assertEqual(rule.read_text(), "keep")

    @unittest.skipUnless(sys.platform == "win32", "Windows PowerShell entry point")
    def test_powershell_entrypoint_handles_spaces_and_unicode(self):
        script = ROOT / "Install-Skills.ps1"
        process = subprocess.run([r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe", "-NoProfile",
                                  "-ExecutionPolicy", "Bypass", "-File", str(script), "-PythonPath", sys.executable,
                                  "-AntigravityDir", str(self.antigravity), "-CodexDir", str(self.codex),
                                  "-RulesDir", str(self.rules), "-Json"], capture_output=True, text=True, timeout=30)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual(json.loads(process.stdout)["antigravity_dir"], str(self.antigravity))

    @unittest.skipUnless(sys.platform == "win32", "Windows PowerShell entry point")
    def test_powershell_can_install_only_desktop_without_routing(self):
        process = subprocess.run([r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe", "-NoProfile",
                                  "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "Install-Skills.ps1"),
                                  "-PythonPath", sys.executable, "-AntigravityDir", str(self.antigravity),
                                  "-CodexDir", str(self.codex), "-RulesDir", str(self.rules),
                                  "-Skill", "antigravity-codex-desktop-test", "-NoRouting", "-Json"],
                                 capture_output=True, text=True, timeout=30)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual(json.loads(process.stdout)["installed_skills"], ["antigravity-codex-desktop-test"])
        self.assertFalse(self.rules.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
