# Antigravity–Codex Skills

A reusable skill pack for coordinating Antigravity and ChatGPT/Codex through **Antigravity-Codex-MCP**, with independent verification, shared workspace context, and Windows desktop testing that prefers cua.ai and falls back to Computer Use.

[Tiếng Việt](README.vi.md)

Antigravity coordinates the work, Codex implements scoped changes, and both agents review the evidence before declaring a task complete. Context is stored in explicit workspace files so later jobs can resume without repeating the same investigation.

This repository contains the **skills, installer, memory helpers, and tests**. The `chatgpt_codex` MCP bridge is a separate prerequisite; this pack does not install or replace it.

## Included skills

| Skill | Purpose |
| --- | --- |
| [`antigravity-codex-orchestrator`](skills/antigravity-codex-orchestrator/SKILL.md) | Delegate implementation to Codex, track MCP jobs, coordinate verification, and iterate on findings. |
| [`antigravity-codex-verifier`](skills/antigravity-codex-verifier/SKILL.md) | Write and execute meaningful checks, request a fresh Codex review, and compare results against acceptance criteria. |
| [`antigravity-codex-memory`](skills/antigravity-codex-memory/SKILL.md) | Share compact checkpoints, source-backed facts, executed checks, and review evidence between jobs. |
| [`antigravity-codex-desktop-test`](skills/antigravity-codex-desktop-test/SKILL.md) | Test a real Windows application using the installed cua.ai skill first, with Computer Use fallback; record expected versus actual behavior and repeat affected cases after fixes. |

The skill instructions currently use Vietnamese. This README provides the English installation and usage guide.

## Requirements

- **Python 3.10 or later.** The installer and runtime helpers use the standard library.
- **Windows PowerShell 5.1 or later** for the Windows installation wrappers.
- **Antigravity and/or Codex** with access to the project workspace.
- For coordinated MCP jobs: a working **Antigravity-Codex-MCP** installation exposing `chatgpt_codex` and its `codex_status`, `codex_ask`, and `codex_result` tools. Client-side tool names may include a server prefix.
- For desktop testing: a session with the **cua.ai skill/runtime** (usually `cua-driver`, through CLI or connected MCP) and access to the Windows desktop and target application. If cua.ai is absent or unavailable, the skill falls back to the **host Computer Use plugin** and its documented runtime.

Installing this pack does not install cua.ai or Computer Use, change account authentication, or grant desktop access to a CLI worker.

## Installation

Clone this repository or extract a packaged ZIP, then open a terminal in its root directory.

### Install the complete workflow

```powershell
.\Install-Skills.cmd
```

The default installation targets are:

| Content | Destination |
| --- | --- |
| Antigravity skills | `%USERPROFILE%\.gemini\config\skills` |
| Codex skills | `%USERPROFILE%\.codex\skills` |
| Antigravity routing rule | `%USERPROFILE%\.gemini\config\rules\antigravity-codex-routing.md` |

The routing rule selects the coordination workflow for coding tasks and the desktop skill for GUI testing. Explicit user instructions take precedence.

Reload Antigravity's skills and rules, or restart the application. Start a new Codex turn or chat if the new skills have not yet appeared in its available skills.

### Install only desktop testing

```powershell
.\Install-Skills.cmd -Skill antigravity-codex-desktop-test -NoRouting
```

The standalone desktop skill can run directly in a session that has cua.ai or Computer Use. The other skills are needed only when using their coordination or shared-memory workflows.

`-NoRouting` skips writing the routing rule. It preserves a rule that was installed previously; remove that specific rule separately if you want to stop automatic routing.

### Customize installation paths

```powershell
.\Install-Skills.cmd -PythonPath "C:\Path\To\python.exe" -AntigravityDir "D:\AgentConfig\skills" -RulesDir "D:\AgentConfig\rules" -CodexDir "D:\CodexConfig\skills"
```

Use custom paths when your Antigravity edition or skill manager uses a different location. The defaults above match the Antigravity App layout used by this pack.

The Python entry point accepts the same path choices:

```powershell
python -B install_skills.py --skill antigravity-codex-desktop-test --no-routing
```

Repeat `--skill` to select several skills; omit it to install all four. For PowerShell array arguments, invoke `Install-Skills.ps1` directly with a `-Skill` array.

The installer checks for conflicting files before writing, preserves unrelated skills, backs up modified managed files, and supports repeated installation. Administrator access is not required for the default per-user locations.

## Usage

### Delegate implementation and verify the result

In Antigravity:

```text
Use antigravity-codex-orchestrator to fix this issue in the current workspace.
Delegate implementation to Codex, write and run meaningful tests, request a fresh
Codex review, and fix any remaining findings. Save a compact checkpoint so the
next session can continue without repeating the investigation.
```

In a Codex session that supports skill invocation:

```text
Use $antigravity-codex-verifier to verify the current changes against the original
acceptance criteria. Inspect the actual code, test results, and review evidence.
```

The implementation workflow follows these stages:

1. Read project instructions and restore the shared task brief, or define acceptance criteria for a new task.
2. Submit one scoped `codex_ask` job, save its job ID, and poll `codex_result` until it finishes.
3. Inspect the changes and execute checks derived from the acceptance criteria.
4. Request a **new, read-only Codex review job** against the current code and evidence.
5. Address findings, rerun affected checks, and review the final version. Each batch allows up to three fix rounds before saving a checkpoint and reporting unresolved work.
6. Complete the task only when the recorded evidence remains current and the required checks and reviews support the criteria.

Only one agent edits product code at a time. Worker prompts carry `BRIDGE_ROLE=executor` or `BRIDGE_ROLE=reviewer` to prevent recursive delegation. Agreement between models is not a substitute for executed tests or observed application behavior.

### Test a desktop application

In a session with cua.ai or Computer Use:

```text
Use $antigravity-codex-desktop-test to test the Windows application in this
workspace. Prefer the installed cua.ai skill (usually cua-driver); fall back to
Computer Use if unavailable. Check the main workflow and reported regression.
Record the backend, tested build, expected versus actual results, and evidence.
After an authorized fix, rerun the failed case and affected regression cases.
```

The skill checks for the installed cua.ai skill and probes its CLI or connected MCP in the **session that will perform the test**. If unavailable, it records the reason and probes the host's Computer Use runtime. It selects a returned application/window and follows the chosen tool's observation, action, and verification rules. cua.ai tests do not require `node_repl` or `@oai/sky`; those are used only when the Computer Use host documents that runtime.

Reports are stored under:

```text
.agent-bridge/desktop/<task-id>/<run-id>/report.md
```

Each case records `PASS`, `FAIL`, `BLOCKED`, or `NOT_RUN`, together with its acceptance criterion, preconditions, expected behavior, actual observations, and evidence references. Reports include the selected backend, transport/version, capability results, and any fallback reason. Screenshots are recorded as files only when a real artifact was exported; tool-only screenshots are identified as such.

**Desktop capability does not transfer through MCP.** The current bridge runs temporary Codex CLI jobs and can read desktop chat context. It does not send commands into an existing desktop chat. A CLI worker can test with cua.ai if its own CLI/MCP reaches the target desktop. If neither cua.ai nor Computer Use is usable, the skill records `BLOCKED` and prepares a compact handoff for a capable session. Tool switching must respect permission denials and confirmation requirements.

## Shared context and evidence

Each project workspace has its own `.agent-bridge/` directory containing task state, source-backed facts, check results, logs, review artifacts, and optional desktop reports.

The memory helper supports:

- Compact JSON briefs, with a default budget of approximately 12,000 **characters**.
- Explicit distinctions between observations, decisions, and inferences.
- Source fingerprints to identify stale context and evidence.
- Atomic updates, locking, and expected revisions to prevent stale writes.
- Executed command checks with exit codes, timeouts, output artifacts, and source snapshots.
- A completion gate requiring current successful command checks and separate Antigravity/Codex review records covering the declared criteria and files.

For the command schema and examples, see the [memory reference](skills/antigravity-codex-memory/references/commands.md).

This is shared **file-based context**. It does not synchronize hidden chat state, model memory, or token caches. Keep credentials, full transcripts, and unnecessary private data out of the shared brief. Workspace memory and local reports are excluded from this repository and release packages.

## Verification limits

- Skills provide instructions for an agent to follow; they do not run a background coordinator by themselves.
- The memory gate checks evidence links, fingerprints, declared coverage, and recorded verdicts. It does not authenticate reviewer identity or prove semantic correctness.
- The current `finish` gate handles **command checks and review records**, not GUI observations. A successful gate result does not establish that desktop tests passed. A GUI-only task may not meet that gate's command-evidence requirements.
- Build success, unit tests, text review, and screenshots each support different claims. Missing desktop capability must remain a blocker for criteria requiring live UI observation.
- The desktop skill follows the selected cua.ai or Computer Use runtime's restrictions and confirmation requirements. It does not automate the Codex/ChatGPT UI to bypass a missing execution capability.

## Development

Run the local test suite:

```powershell
python -B -m unittest discover -s tests -v
```

The default suite uses isolated temporary fixtures. It does not contact Codex or operate a desktop application. The GitHub Actions workflow runs these checks and a package smoke test on Windows with Python 3.10, 3.11, and 3.13.

An optional live workflow test calls the locally installed MCP bridge and uses the configured Codex account:

```powershell
python -B tests/live_workflow.py
```

Run it explicitly when a live integration check is needed. It creates a temporary parser fixture, reproduces a failure, delegates a fix, reruns the unchanged tests, requests a fresh review, and evaluates the completion gate. It may consume account usage and is excluded from CI.

### Build an installable ZIP

```powershell
python -B build_pack.py dist/Antigravity-Codex-Skills
```

This creates an extracted package and `dist/Antigravity-Codex-Skills.zip`. The package includes the installers, both READMEs, changelog, license, routing rule, skills, and `SHA256SUMS.txt`. Tests, local reports, repository metadata, and workspace memory are excluded.

If no output path is supplied, the builder exports to `~/Downloads/Antigravity-Codex-Skills` and a neighboring ZIP.

### Repository layout

```text
.
├── .github/workflows/ci.yml      # Windows tests and package smoke test
├── skills/                      # Four skills, references, and helpers
├── tests/                       # Local tests and an opt-in live MCP scenario
├── install_skills.py            # Installer implementation
├── Install-Skills.ps1           # PowerShell entry point
├── Install-Skills.cmd           # Windows convenience wrapper
├── build_pack.py                # Installable ZIP builder
├── scripts/release/             # Cross-platform release build and readiness checks
├── antigravity-codex-routing.md # Antigravity routing rule
├── README.md                    # English guide
└── README.vi.md                 # Vietnamese guide
```

## Publish to GitHub

Add a dated `## [X.Y.Z]` entry to `CHANGELOG.md`, then validate and build the release locally:

```powershell
.\scripts\release\validate-release-readiness.ps1 -Version X.Y.Z
.\scripts\release\build-package.ps1 -Version X.Y.Z
.\scripts\release\validate-release-readiness.ps1 -Version X.Y.Z -PackageZip dist/Antigravity-Codex-Skills-vX.Y.Z.zip
```

Commit and push the changes, then create and push the matching tag:

```powershell
git tag -a vX.Y.Z -m "Release vX.Y.Z"
git push origin main
git push origin vX.Y.Z
```

The release workflow runs unit tests and package smoke tests on Linux, Windows, and macOS before publishing `Antigravity-Codex-Skills-vX.Y.Z.zip` and the `Antigravity-Codex-Skills.zip` alias. Release notes come from the matching changelog entry. Tags containing a hyphen are skipped; this workflow publishes stable releases only. The Windows PowerShell installer tests run on Windows; the Python tests and Bash package tests also run on Linux and macOS.

## Uninstall

Remove only the installed skill directories listed in the table above from the selected agent skill locations. Remove `antigravity-codex-routing.md` from the rules directory if you installed it, then reload the agents.

Uninstalling the skill pack does not remove project `.agent-bridge/` data or uninstall the `chatgpt_codex` MCP bridge. If you deployed the skills through a separate Skills Manager, use that manager's remove or undeploy operation.
