import concurrent.futures
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills/antigravity-codex-memory/scripts"
sys.path.insert(0, str(SCRIPTS))
from bridge_memory import Memory, encode


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="bridge-memory-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.memory = Memory(self.root)
        self.memory.init()
        (self.root / "product.py").write_text("result = 42\n", encoding="utf-8")
        (self.root / "test_product.py").write_text("assert 1 + 1 == 2\n", encoding="utf-8")
        self.paths = ["product.py", "test_product.py"]
        self.task = self.memory.start({"id": "task", "title": "fixture", "objective": "Deliver a verified result",
                                       "criteria": [{"id": "AC1", "text": "Return 42"}], "paths": self.paths})

    def check(self, code="print('check passed')", paths=None):
        return self.memory.run("task", "test", paths or self.paths, [sys.executable, "-c", code], timeout=5)

    def review(self, actor, check, paths=None, verdict="pass", criteria=None, findings=None):
        source = self.root / ".agent-bridge/artifacts" / (actor + ".txt")
        source.parent.mkdir(exist_ok=True, parents=True)
        source.write_text("Independent report: " + actor + " " + verdict, encoding="utf-8")
        return self.memory.review("task", {"actor": actor, "verdict": verdict, "criteria": criteria or ["AC1"],
                                           "checks": [check["id"]], "paths": paths or self.paths,
                                           "findings": findings or [], "summary": "Executed check and inspected result",
                                           "source_artifact": str(source)})

    def both_reviews(self, check):
        for actor in ("antigravity", "codex-review"):
            self.review(actor, check)

    def test_two_pass_reviews_and_executed_check_allow_finish(self):
        check = self.check()
        self.assertEqual(check["exit_code"], 0)
        self.both_reviews(check)
        result = self.memory.finish("task", 1)
        self.assertTrue(result["complete"], result)
        self.assertEqual(self.memory.task("task")["stage"], "complete")

    def test_one_review_is_insufficient(self):
        self.review("codex-review", self.check())
        result = self.memory.finish("task", 1)
        self.assertFalse(result["complete"])
        self.assertIn("antigravity: no review", result["issues"])

    def test_failed_check_cannot_complete(self):
        check = self.check("raise SystemExit(3)")
        self.both_reviews(check)
        self.assertFalse(self.memory.finish("task", 1)["complete"])

    def test_changed_source_requires_new_check_not_only_new_review(self):
        check = self.check()
        (self.root / "product.py").write_text("result = 43\n")
        self.both_reviews(check)
        result = self.memory.finish("task", 1)
        self.assertFalse(result["complete"])
        self.assertTrue(any("source files changed" in issue for issue in result["issues"]))
        fresh = self.check()
        self.both_reviews(fresh)
        self.assertTrue(self.memory.finish("task", 1)["complete"])

    def test_log_tampering_invalidates_evidence(self):
        check = self.check()
        self.both_reviews(check)
        path = self.root / next(iter(check["artifacts"]))
        path.write_text("fake output")
        self.assertFalse(self.memory.finish("task", 1)["complete"])

    def test_review_artifact_tampering_invalidates_evidence(self):
        self.both_reviews(self.check())
        (self.root / ".agent-bridge/artifacts/codex-review.txt").write_text("changed verdict")
        self.assertFalse(self.memory.finish("task", 1)["complete"])

    def test_uncovered_files_prevent_completion(self):
        check = self.check(paths=["product.py"])
        self.both_reviews(check)
        self.assertFalse(self.memory.finish("task", 1)["complete"])

    def test_unknown_or_findings_block_completion(self):
        check = self.check()
        self.review("antigravity", check)
        self.review("codex-review", check, verdict="unknown")
        self.assertFalse(self.memory.finish("task", 1)["complete"])
        with self.assertRaisesRegex(ValueError, "unresolved findings"):
            self.review("codex-review", check, findings=["off by one"])

    def test_missing_file_is_stale_even_if_it_never_existed(self):
        self.memory.remember(0, [{"id": "missing", "kind": "inference", "text": "Possible test location", "sources": ["missing.py"]}])
        self.assertTrue(self.memory.brief()["facts"][0]["stale"])

    def test_facts_are_reused_then_marked_stale_after_source_edit(self):
        self.memory.remember(0, [{"id": "entry", "kind": "observed", "text": "Entry in product.py", "sources": ["product.py"]}])
        self.assertFalse(self.memory.brief()["facts"][0]["stale"])
        reloaded = Memory(self.root)
        self.assertEqual(reloaded.brief()["facts"][0]["id"], "entry")
        (self.root / "product.py").write_text("changed")
        self.assertTrue(reloaded.brief()["facts"][0]["stale"])

    def test_bounded_brief_is_valid_json_with_omissions(self):
        facts = [{"id": "fact" + str(i), "kind": "observed", "text": "Long observation " * 90, "sources": ["product.py"]} for i in range(15)]
        self.memory.remember(0, facts)
        brief = self.memory.brief("task", 1800)
        self.assertLessEqual(len(encode(brief)), 1800)
        self.assertGreater(brief["omitted"]["facts"], 0)
        self.assertEqual(json.loads(encode(brief))["task"]["id"], "task")

    def test_cas_and_checkpoint_keep_job_id(self):
        job_id = "12345678-1234-4234-8234-123456789abc"
        current = self.memory.update("task", 1, {"job_id": job_id, "next_action": "Poll this job", "stage": "implementing"})
        self.assertEqual(current["revision"], 2)
        self.assertEqual(Memory(self.root).brief("task")["task"]["job_id"], job_id)
        with self.assertRaisesRegex(ValueError, "Stale revision"):
            self.memory.update("task", 1, {"summary": "stale writer"})
        with self.assertRaisesRegex(ValueError, "Use finish"):
            self.memory.update("task", 2, {"stage": "complete"})

    def test_brief_prioritizes_relevant_older_facts(self):
        (self.root / "unrelated.txt").write_text("other subsystem")
        self.memory.remember(0, [{"id": "relevant", "kind": "observed", "text": "Parser entry point", "sources": ["product.py"]}])
        self.memory.remember(1, [{"id": "recent", "kind": "observed", "text": "Unrelated observation", "sources": ["unrelated.txt"]}])
        self.assertEqual(self.memory.brief("task")["facts"][0]["id"], "relevant")

    def test_concurrent_updates_do_not_lose_state(self):
        def update(value):
            try:
                return Memory(self.root).update("task", 1, {"summary": value})["revision"]
            except ValueError:
                return "stale"
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(update, ["first", "second"]))
        self.assertCountEqual(results, [2, "stale"])

    def test_path_traversal_and_linked_store_are_refused(self):
        with self.assertRaises(ValueError):
            self.memory.snapshot(["../outside"])
        linked_root = self.root / "linked-root"
        linked_root.mkdir()
        link = linked_root / ".agent-bridge"
        try:
            link.symlink_to(self.root / ".agent-bridge", target_is_directory=True)
        except OSError as error:
            self.skipTest(str(error))
        try:
            with self.assertRaises(ValueError):
                Memory(linked_root)
        finally:
            link.unlink()

    def test_check_that_mutates_inputs_is_unstable(self):
        check = self.check("from pathlib import Path; Path('product.py').write_text('modified')")
        self.assertEqual(check["exit_code"], 0)
        self.assertFalse(check["stable"])
        self.both_reviews(check)
        self.assertFalse(self.memory.finish("task", 1)["complete"])

    def test_timeout_stops_owned_child(self):
        code = "import subprocess,sys,time; subprocess.Popen([sys.executable,'-c',\"import time;from pathlib import Path;time.sleep(2);Path('escaped.txt').write_text('bad')\"]);time.sleep(10)"
        check = self.memory.run("task", "timeout", self.paths, [sys.executable, "-c", code], timeout=1)
        self.assertEqual(check["failure"], "timeout")
        time.sleep(1.4)
        self.assertFalse((self.root / "escaped.txt").exists())

    def test_cli_runner_and_finish_return_failure_codes(self):
        script = SCRIPTS / "bridge_memory.py"
        base = [sys.executable, str(script), "--workspace", str(self.root)]
        run = subprocess.run(base + ["run", "--task", "task", "--label", "failing", "--paths", *self.paths, "--", sys.executable, "-c", "raise SystemExit(4)"], capture_output=True, text=True)
        self.assertEqual(run.returncode, 2, run.stderr)
        self.assertEqual(json.loads(run.stdout)["exit_code"], 4)
        finish = subprocess.run(base + ["finish", "--task", "task", "--expected-revision", "1"], capture_output=True, text=True)
        self.assertEqual(finish.returncode, 2)
        self.assertFalse(json.loads(finish.stdout)["complete"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
