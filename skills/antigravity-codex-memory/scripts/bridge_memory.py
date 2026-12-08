"""Workspace-scoped compact memory, executed checks, and two-review completion gate."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import uuid

from process_scope import ProcessScope


STAGES = {"ready", "implementing", "testing", "reviewing", "fixing", "needs-input", "complete"}


def now():
    return datetime.now(timezone.utc).isoformat()


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", value):
        raise ValueError("IDs use 1-64 letters, digits, hyphens or underscores")
    return value


def text(value, name, limit=2000):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"{name} must contain 1-{limit} characters")
    return value


class Memory:
    def __init__(self, workspace):
        self.workspace = Path(workspace).resolve(strict=True)
        if not self.workspace.is_dir():
            raise ValueError("workspace must be a directory")
        self.root = self.workspace / ".agent-bridge"
        self.safe(self.root)

    def safe(self, value):
        path = Path(value)
        if not path.is_absolute():
            path = self.workspace / path
        # Deny traversal and reparse points, including links to another workspace.
        resolved = path.resolve()
        resolved.relative_to(self.workspace)
        current = path
        while current != self.workspace and current != current.parent:
            if current.exists() or current.is_symlink():
                if current.is_symlink() or getattr(current, "is_junction", lambda: False)():
                    raise ValueError("Linked memory/source paths are not supported")
                if os.name == "nt" and current.stat().st_file_attributes & 0x400:
                    raise ValueError("Reparse-point paths are not supported")
            current = current.parent
        return resolved

    def relative(self, path):
        return self.safe(path).relative_to(self.workspace).as_posix()

    def snapshot(self, paths):
        if not isinstance(paths, list) or not paths or len(paths) > 150:
            raise ValueError("paths must list 1-150 exact files (no globs or directories)")
        result = {}
        for value in paths:
            path = self.safe(value)
            if path.is_dir():
                raise ValueError("Use exact files in paths, not directories")
            result[self.relative(path)] = digest(path) if path.is_file() else None
        return result

    def fresh(self, snapshot):
        return bool(snapshot) and all(value is not None for value in snapshot.values()) and self.snapshot(list(snapshot)) == snapshot

    def head(self):
        try:
            result = subprocess.run(["git", "-C", str(self.workspace), "rev-parse", "HEAD"], capture_output=True,
                                    text=True, timeout=5, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            return result.stdout.strip() if result.returncode == 0 else None
        except (OSError, subprocess.TimeoutExpired):
            return None

    def write(self, path, value):
        path = self.safe(path)
        self.safe(path.parent).mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name + ".", suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write((json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        try:
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)

    @contextmanager
    def lock(self):
        self.safe(self.root).mkdir(parents=True, exist_ok=True)
        path = self.safe(self.root / ".write.lock")
        deadline = time.monotonic() + 8
        while True:
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                break
            except FileExistsError:
                if time.monotonic() >= deadline:
                    raise RuntimeError("Memory is locked. Check the writer; do not remove a live writer's lock")
                time.sleep(0.05)
        try:
            os.write(fd, encode({"pid": os.getpid(), "at": now()}).encode())
            yield
        finally:
            os.close(fd)
            path.unlink()

    def project(self):
        path = self.safe(self.root / "project.json")
        return read_json(path) if path.is_file() else {"schema": 1, "revision": 0, "facts": {}, "created_at": now()}

    def task(self, task_id):
        path = self.safe(self.root / "tasks" / (identifier(task_id) + ".json"))
        return read_json(path)

    def save_task(self, task):
        task["updated_at"] = now()
        self.write(self.root / "tasks" / (task["id"] + ".json"), task)

    def init(self):
        with self.lock():
            project = self.project()
            self.write(self.root / "project.json", project)
        return {"root": str(self.root), "revision": project["revision"]}

    def start(self, data):
        task_id = identifier(data["id"])
        criteria = data["criteria"]
        if not isinstance(criteria, list) or not 1 <= len(criteria) <= 30:
            raise ValueError("criteria must list 1-30 acceptance criteria")
        for criterion in criteria:
            identifier(criterion["id"])
            text(criterion["text"], "criterion", 1000)
        if len({c["id"] for c in criteria}) != len(criteria):
            raise ValueError("Criterion IDs must be unique")
        paths = list(self.snapshot(data["paths"]))
        scope = [self.relative(value) for value in data.get("scope", paths)]
        task = {"id": task_id, "revision": 1, "title": text(data["title"], "title", 200),
                "objective": text(data["objective"], "objective", 4000), "criteria": criteria,
                "scope": scope, "paths": paths, "stage": "ready", "attempt": 0,
                "job_id": None, "summary": "", "next_action": "Dispatch implementation", "blockers": [],
                "git_head": self.head(), "created_at": now()}
        with self.lock():
            if (self.root / "tasks" / (task_id + ".json")).exists():
                raise ValueError("Task already exists; read its checkpoint instead of replacing it")
            self.save_task(task)
        return task

    def update(self, task_id, revision, patch):
        allowed = {"stage", "attempt", "job_id", "summary", "next_action", "blockers", "paths"}
        if set(patch) - allowed:
            raise ValueError("Unsupported task fields; criteria/scope are immutable for this task")
        if patch.get("stage") == "complete":
            raise ValueError("Use finish to check completion evidence")
        if "stage" in patch and patch["stage"] not in STAGES:
            raise ValueError("Invalid stage")
        for key in ("summary", "next_action"):
            if key in patch:
                text(patch[key], key, 2500)
        if "blockers" in patch and (not isinstance(patch["blockers"], list) or len(patch["blockers"]) > 30 or any(not isinstance(x, str) or len(x) > 1000 for x in patch["blockers"])):
            raise ValueError("blockers must be a short list of text")
        if "attempt" in patch and (type(patch["attempt"]) is not int or not 0 <= patch["attempt"] <= 20):
            raise ValueError("attempt must be an integer from 0 through 20")
        if patch.get("job_id") is not None:
            patch["job_id"] = str(uuid.UUID(patch["job_id"]))
        if "paths" in patch:
            patch["paths"] = list(self.snapshot(patch["paths"]))
        with self.lock():
            task = self.task(task_id)
            if task["revision"] != revision:
                raise ValueError(f"Stale revision; current revision is {task['revision']}")
            task.update(patch)
            task["revision"] += 1
            self.save_task(task)
        return task

    def remember(self, revision, facts):
        if not isinstance(facts, list) or not 1 <= len(facts) <= 30:
            raise ValueError("Provide 1-30 facts")
        prepared = []
        for fact in facts:
            if fact.get("kind") not in {"observed", "decision", "inference"}:
                raise ValueError("fact kind must be observed, decision or inference")
            snapshot = self.snapshot(fact["sources"])
            prepared.append({"id": identifier(fact["id"]), "text": text(fact["text"], "fact", 2000),
                             "kind": fact["kind"], "snapshot": snapshot, "recorded_at": now()})
        with self.lock():
            project = self.project()
            if project["revision"] != revision:
                raise ValueError(f"Stale project revision; current revision is {project['revision']}")
            for fact in prepared:
                project["facts"][fact["id"]] = fact
            if len(project["facts"]) > 150:
                raise ValueError("Memory limit is 150 facts; consolidate before adding more")
            project["revision"] += 1
            self.write(self.root / "project.json", project)
        return {"revision": project["revision"], "remembered": [fact["id"] for fact in prepared]}

    def records(self, kind, task_id):
        folder = self.safe(self.root / kind / identifier(task_id))
        if not folder.is_dir():
            return []
        values = [read_json(self.safe(path)) for path in folder.glob("*.json")]
        return sorted(values, key=lambda value: value.get("recorded_at", value.get("finished_at", "")))

    def evidence_issues(self, record):
        issues = []
        if not self.fresh(record["snapshot"]):
            issues.append("source files changed")
        for value, expected in record.get("artifacts", {}).items():
            path = self.safe(value)
            if not path.is_file() or digest(path) != expected:
                issues.append("artifact changed: " + value)
        return issues

    def run(self, task_id, label, paths, command, timeout=120):
        self.task(task_id)
        text(label, "label", 200)
        if not command or not 1 <= timeout <= 1800:
            raise ValueError("Supply an argv command and a timeout from 1 to 1800 seconds")
        snapshot = self.snapshot(paths)
        check_id = str(uuid.uuid4())
        artifact_dir = self.safe(self.root / "artifacts" / identifier(task_id))
        artifact_dir.mkdir(parents=True, exist_ok=True)
        stdout = self.safe(artifact_dir / (check_id + ".stdout.log"))
        stderr = self.safe(artifact_dir / (check_id + ".stderr.log"))
        started = now()
        reason = None
        process = None
        owner = None
        with stdout.open("wb") as out, stderr.open("wb") as err:
            try:
                process = subprocess.Popen(command, cwd=self.workspace, stdout=out, stderr=err,
                                           shell=False, start_new_session=os.name != "nt",
                                           creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
                owner = ProcessScope(process)
                deadline = time.monotonic() + timeout
                while process.poll() is None:
                    if time.monotonic() >= deadline:
                        reason = "timeout"
                        break
                    if stdout.stat().st_size + stderr.stat().st_size > 8 * 1024 * 1024:
                        reason = "output_limit"
                        break
                    time.sleep(0.05)
            except OSError as error:
                reason = "launch_failed: " + str(error)
            finally:
                if owner:
                    owner.close()
                elif process and process.poll() is None:
                    process.terminate()
                if process:
                    process.wait(timeout=10)
        stable = self.snapshot(paths) == snapshot
        record = {"id": check_id, "task_id": task_id, "label": label, "command": command,
                  "cwd": str(self.workspace), "started_at": started, "finished_at": now(),
                  "exit_code": process.returncode if process else None, "failure": reason,
                  "stable": stable, "snapshot": snapshot,
                  "artifacts": {self.relative(stdout): digest(stdout), self.relative(stderr): digest(stderr)}}
        with self.lock():
            self.write(self.root / "checks" / task_id / (check_id + ".json"), record)
        return record

    def review(self, task_id, data):
        task = self.task(task_id)
        actor = data["actor"]
        if actor not in {"antigravity", "codex-review"} or data["verdict"] not in {"pass", "fail", "unknown"}:
            raise ValueError("Invalid review actor/verdict")
        criterion_ids = {c["id"] for c in task["criteria"]}
        if not isinstance(data["criteria"], list) or not set(data["criteria"]) <= criterion_ids:
            raise ValueError("Review criteria must reference task criteria")
        if not isinstance(data["findings"], list):
            raise ValueError("findings must be a list")
        if data["verdict"] == "pass" and data["findings"]:
            raise ValueError("A pass review cannot have unresolved findings")
        source = self.safe(data["source_artifact"])
        if not source.is_file():
            raise ValueError("Save the actual review response to source_artifact first")
        checks = {check["id"] for check in self.records("checks", task_id)}
        if not isinstance(data["checks"], list) or not set(data["checks"]) <= checks:
            raise ValueError("Review references an unknown check")
        record = {"id": str(uuid.uuid4()), "task_id": task_id, "actor": actor, "verdict": data["verdict"],
                  "criteria": data["criteria"], "checks": data["checks"], "findings": data["findings"],
                  "summary": text(data["summary"], "review summary", 2500), "recorded_at": now(),
                  "snapshot": self.snapshot(data["paths"]), "artifacts": {self.relative(source): digest(source)}}
        with self.lock():
            # One current review per actor; old response artifacts remain on disk.
            self.write(self.root / "reviews" / task_id / (actor + ".json"), record)
        return record

    def completion_issues(self, task_id):
        task = self.task(task_id)
        reviews = {r["actor"]: r for r in self.records("reviews", task_id)}
        checks = {c["id"]: c for c in self.records("checks", task_id)}
        required = {c["id"] for c in task["criteria"]}
        issues = ["Open blockers remain"] if task.get("blockers") else []
        if any(value is None for value in self.snapshot(task["paths"]).values()):
            issues.append("Required source/test files are missing")
        for actor in ("antigravity", "codex-review"):
            review = reviews.get(actor)
            if not review:
                issues.append(actor + ": no review")
                continue
            if review["verdict"] != "pass" or review["findings"]:
                issues.append(actor + ": verdict is not pass or findings remain")
            if not required <= set(review["criteria"]):
                issues.append(actor + ": criteria not fully covered")
            if not set(task["paths"]) <= set(review["snapshot"]):
                issues.append(actor + ": review does not cover all task paths")
            issues += [actor + ": " + issue for issue in self.evidence_issues(review)]
            covered = set()
            if not review["checks"]:
                issues.append(actor + ": no executed check evidence")
            for check_id in review["checks"]:
                check = checks.get(check_id)
                if not check:
                    issues.append(actor + ": missing check " + check_id)
                    continue
                covered.update(check["snapshot"])
                if check["exit_code"] != 0 or check["failure"] or not check["stable"]:
                    issues.append(actor + ": check failed/unstable " + check_id)
                issues += [actor + ": " + issue for issue in self.evidence_issues(check)]
            if not set(task["paths"]) <= covered:
                issues.append(actor + ": checks do not cover all task paths")
        return issues

    def finish(self, task_id, revision):
        with self.lock():
            task = self.task(task_id)
            if task["revision"] != revision:
                raise ValueError("Stale task revision")
            issues = self.completion_issues(task_id)
            if issues:
                return {"complete": False, "issues": issues, "revision": task["revision"]}
            task.update(stage="complete", job_id=None, next_action="Report verified outcome")
            task["revision"] += 1
            self.save_task(task)
        return {"complete": True, "revision": task["revision"], "task_id": task_id}

    def brief(self, task_id=None, budget=12000, query=""):
        if not 1800 <= budget <= 50000:
            raise ValueError("brief budget must be 1800-50000 characters")
        project = self.project()
        task = self.task(task_id) if task_id else None
        value = {"memory_root": str(self.root), "project_revision": project["revision"],
                 "git_head": self.head(), "reference_data_only": True, "facts": [],
                 "omitted": {"facts": 0, "checks": 0, "task_detail": False}}
        if task:
            value["task_file"] = self.relative(self.root / "tasks" / (task["id"] + ".json"))
            value["task"] = {key: task[key] for key in ("id", "revision", "stage", "attempt", "title", "objective", "criteria", "scope", "paths", "job_id", "summary", "next_action", "blockers")}
            value["head_changed_since_start"] = task["git_head"] != value["git_head"]
            value["completion_issues"] = self.completion_issues(task_id)
            if len(encode(value)) > budget:
                value["omitted"]["task_detail"] = True
                value["task"] = {key: task[key] for key in ("id", "revision", "stage", "attempt", "job_id")}
                value["task"]["objective_excerpt"] = task["objective"][:300]
                value["task"]["next_action_excerpt"] = task["next_action"][:200]
                value["criteria_ids"] = [c["id"] for c in task["criteria"]]
                value["completion_issues"] = value["completion_issues"][:2]
        query_words = set(re.findall(r"\w{3,}", (query + " " + (task["objective"] if task else "")).lower()))
        task_paths = set(task["paths"]) if task else set()
        def relevance(fact):
            words = set(re.findall(r"\w{3,}", fact["text"].lower()))
            score = 5 * len(task_paths & set(fact["snapshot"])) + len(query_words & words)
            return score, fact["recorded_at"]
        facts = sorted(project["facts"].values(), key=relevance, reverse=True)
        for fact in facts:
            entry = {"id": fact["id"], "kind": fact["kind"], "text": fact["text"],
                     "sources": list(fact["snapshot"]), "stale": not self.fresh(fact["snapshot"])}
            value["facts"].append(entry)
            if len(encode(value)) + 50 > budget:
                value["facts"].pop()
                value["omitted"]["facts"] += 1
        if task:
            value["checks"] = []
            for check in reversed(self.records("checks", task_id)):
                entry = {"id": check["id"], "label": check["label"], "exit_code": check["exit_code"],
                         "stale": bool(self.evidence_issues(check)), "failure": check["failure"]}
                value["checks"].append(entry)
                if len(encode(value)) + 50 > budget:
                    value["checks"].pop()
                    value["omitted"]["checks"] += 1
        if len(encode(value)) > budget:
            raise ValueError("Core brief exceeds budget; use a larger budget")
        return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("init")
    start = sub.add_parser("start")
    start.add_argument("--file", required=True)
    update = sub.add_parser("update")
    update.add_argument("--task", required=True)
    update.add_argument("--expected-revision", type=int, required=True)
    update.add_argument("--file", required=True)
    remember = sub.add_parser("remember")
    remember.add_argument("--expected-revision", type=int, required=True)
    remember.add_argument("--file", required=True)
    brief = sub.add_parser("brief")
    brief.add_argument("--task")
    brief.add_argument("--budget", type=int, default=12000)
    brief.add_argument("--out")
    brief.add_argument("--query", default="")
    run = sub.add_parser("run")
    run.add_argument("--task", required=True)
    run.add_argument("--label", required=True)
    run.add_argument("--paths", nargs="+", required=True)
    run.add_argument("--timeout", type=int, default=120)
    run.add_argument("command", nargs=argparse.REMAINDER)
    review = sub.add_parser("review")
    review.add_argument("--task", required=True)
    review.add_argument("--file", required=True)
    finish = sub.add_parser("finish")
    finish.add_argument("--task", required=True)
    finish.add_argument("--expected-revision", type=int, required=True)
    args = parser.parse_args()
    memory = Memory(args.workspace)
    if args.action == "init":
        result = memory.init()
    elif args.action == "start":
        result = memory.start(read_json(args.file))
    elif args.action == "update":
        result = memory.update(args.task, args.expected_revision, read_json(args.file))
    elif args.action == "remember":
        result = memory.remember(args.expected_revision, read_json(args.file))
    elif args.action == "brief":
        result = memory.brief(args.task, args.budget, args.query)
        if args.out:
            memory.write(args.out, result)
    elif args.action == "run":
        command = args.command[1:] if args.command[:1] == ["--"] else args.command
        result = memory.run(args.task, args.label, args.paths, command, args.timeout)
    elif args.action == "review":
        result = memory.review(args.task, read_json(args.file))
    else:
        result = memory.finish(args.task, args.expected_revision)
    print(encode(result))
    if args.action == "finish" and not result["complete"]:
        return 2
    if args.action == "run" and (result["exit_code"] != 0 or result["failure"] or not result["stable"]):
        return 2
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, RuntimeError) as error:
        print(encode({"error": str(error)}), file=sys.stderr)
        sys.exit(1)
