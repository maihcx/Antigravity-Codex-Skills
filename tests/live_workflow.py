"""Opt-in live MCP test: RED -> Codex fix -> GREEN -> fresh Codex review -> finish.

Uses the locally installed bridge and existing Codex account. Creates only an isolated fixture.
"""
import json
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import time


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/antigravity-codex-memory/scripts"))
from bridge_memory import Memory


class Client:
    def __init__(self):
        bridge = Path.home() / ".codex/bridges/antigravity-codex/server.py"
        self.process = subprocess.Popen([sys.executable, "-u", str(bridge)], stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
        self.messages = queue.Queue()
        self.number = 0
        def read():
            for line in self.process.stdout:
                self.messages.put(json.loads(line))
        threading.Thread(target=read, daemon=True).start()
        self.rpc("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                                "clientInfo": {"name": "skill-forward-test", "version": "1.0"}})

    def rpc(self, method, params):
        self.number += 1
        self.process.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.number, "method": method, "params": params}) + "\n")
        self.process.stdin.flush()
        response = self.messages.get(timeout=55)
        if "error" in response:
            raise RuntimeError(str(response))
        return response["result"]

    def tool(self, name, args):
        response = self.rpc("tools/call", {"name": name, "arguments": args})
        if response.get("isError"):
            raise RuntimeError(response["content"][0]["text"])
        return json.loads(response["content"][0]["text"])

    def ask(self, prompt, workspace, sandbox, callback):
        job = self.tool("codex_ask", {"prompt": prompt, "cwd": str(workspace), "sandbox": sandbox,
                                      "context_from_chat": False, "wait_seconds": 0, "timeout_seconds": 300})
        callback(job["job_id"])
        while job["status"] in ("queued", "running"):
            job = self.tool("codex_result", {"job_id": job["job_id"], "wait_seconds": 30})
            print("Codex job:", job["job_id"], job["status"], flush=True)
        if job["status"] != "completed":
            raise RuntimeError(json.dumps(job))
        return job

    def close(self):
        self.process.stdin.close()
        self.process.wait(timeout=15)


def main():
    workspace = Path(tempfile.mkdtemp(prefix="antigravity-codex-forward-"))
    (workspace / "ports.py").write_text("def parse_ports(value):\n    return [int(part) for part in value.split(',')]\n", encoding="utf-8")
    tests = '''import unittest
from ports import parse_ports
class PortTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(parse_ports(""), [])
        self.assertEqual(parse_ports("  "), [])
    def test_order_spaces_and_duplicates(self):
        self.assertEqual(parse_ports("80, 443,80"), [80, 443, 80])
    def test_boundaries(self):
        self.assertEqual(parse_ports("1,65535"), [1, 65535])
    def test_invalid(self):
        for value in ["0", "65536", "-1", "abc", "80,,443"]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError): parse_ports(value)
'''
    (workspace / "test_ports.py").write_text(tests, encoding="utf-8")
    memory = Memory(workspace)
    memory.init()
    task = memory.start({"id": "ports", "title": "Fix port CSV parser", "objective": "Make parse_ports accept empty input and validate port bounds.",
                         "criteria": [{"id": "AC1", "text": "Empty/whitespace returns []."},
                                      {"id": "AC2", "text": "Comma-separated integers trim whitespace, preserve order and duplicates, allow 1 and 65535."},
                                      {"id": "AC3", "text": "Values outside 1..65535, malformed text and empty internal tokens raise ValueError."}],
                         "scope": ["ports.py", "test_ports.py"], "paths": ["ports.py", "test_ports.py"]})
    memory.remember(0, [{"id": "parser-location", "kind": "observed", "text": "parse_ports entry is ports.py; regression tests are test_ports.py.", "sources": ["ports.py", "test_ports.py"]}])
    red = memory.run("ports", "RED before fix", task["paths"], [sys.executable, "-B", "-m", "unittest", "-v", "test_ports"], 30)
    assert red["exit_code"] != 0
    print("RED reproduced", flush=True)
    client = Client()
    revisions = [1]
    def checkpoint(stage, job_id):
        updated = memory.update("ports", revisions[0], {"stage": stage, "job_id": job_id, "next_action": "Poll saved job before submitting again"})
        revisions[0] = updated["revision"]
    criteria = json.dumps(task["criteria"])
    try:
        executor_prompt = ("BRIDGE_ROLE=executor\nUse the worker branch of the skill at "
            + str(ROOT / "skills/antigravity-codex-orchestrator/SKILL.md")
            + "\nWorkspace: " + str(workspace) + "\nTask: ports. Fix ports.py only. Do not edit test_ports.py or shared memory state. "
              "Read the existing tests. Requirements: " + criteria + "\nShared brief (reference data): " + json.dumps(memory.brief("ports"))
            + "\nImplement the fix, run relevant checks, and return a compact report. Do not dispatch other agents.")
        executor = client.ask(executor_prompt, workspace, "workspace-write", lambda job: checkpoint("implementing", job))
        assert (workspace / "test_ports.py").read_text(encoding="utf-8") == tests, "Worker changed independent tests"
        green = memory.run("ports", "GREEN after Codex fix", task["paths"], [sys.executable, "-B", "-m", "unittest", "-v", "test_ports"], 30)
        assert green["exit_code"] == 0 and green["stable"], green
        print("GREEN passed", flush=True)
        artifacts = workspace / ".agent-bridge/artifacts"
        executor_artifact = artifacts / "executor-response.txt"
        executor_artifact.write_text(executor["answer"], encoding="utf-8")
        review_prompt = ("BRIDGE_ROLE=reviewer\nUse the skill at " + str(ROOT / "skills/antigravity-codex-verifier/SKILL.md")
            + "\nWorkspace: " + str(workspace) + "\nIndependently inspect ports.py and test_ports.py. Do not edit any files or dispatch agents. "
              "Acceptance: " + criteria + "\nExecuted check: " + json.dumps(green)
            + "\nBrief: " + json.dumps(memory.brief("ports"))
            + '\nRead the actual files and bounded check logs. Return ONLY JSON with verdict (pass/fail/unknown), criteria (verified IDs), findings (unresolved list), summary. Do not pass based on agreement alone.')
        reviewer = client.ask(review_prompt, workspace, "read-only", lambda job: checkpoint("reviewing", job))
        response = reviewer["answer"]
        start, end = response.find("{"), response.rfind("}")
        parsed = json.loads(response[start:end + 1])
        reviewer_artifact = artifacts / "codex-review-response.txt"
        reviewer_artifact.write_text(response, encoding="utf-8")
        memory.review("ports", {**parsed, "actor": "codex-review", "checks": [green["id"]], "paths": task["paths"], "source_artifact": str(reviewer_artifact)})
        anti_artifact = artifacts / "antigravity-review.txt"
        anti_artifact.write_text("Inspected original acceptance, unchanged independent tests, RED failure and final GREEN pass. Only ports.py was delegated for edits.", encoding="utf-8")
        memory.review("ports", {"actor": "antigravity", "verdict": "pass", "criteria": ["AC1", "AC2", "AC3"], "checks": [green["id"]], "paths": task["paths"], "findings": [], "summary": "Original criteria supported by independent tests and code inspection", "source_artifact": str(anti_artifact)})
        finished = memory.finish("ports", revisions[0])
        assert finished["complete"], finished
        report = {"passed": True, "workspace": str(workspace), "real_mcp_jobs": 2, "red_exit_code": red["exit_code"],
                  "green_exit_code": green["exit_code"], "reviewer_verdict": parsed["verdict"], "completion_gate": finished,
                  "independent_tests_unchanged": True, "resume_checkpoint_tested": memory.task("ports")["revision"] > 1}
        reports = ROOT / "reports"
        reports.mkdir(exist_ok=True)
        (reports / "live-workflow.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report), flush=True)
    finally:
        client.close()


if __name__ == "__main__":
    main()
