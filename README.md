<p align="center"><img src="assets/logo.png" width="240" alt="A scientist looking back after an interruption"></p>
<h1 align="center">Quiet, I'm Sciencing</h1>
<p align="center"><em>Ask a question. Keep the evidence. Check the answer.</em></p>
<p align="center">
<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-287c65" alt="MIT license"></a>
<a href="#quick-start"><img src="https://img.shields.io/badge/version-0.2.0-4268b2" alt="Version 0.2.0"></a>
<a href="#install"><img src="https://img.shields.io/badge/platforms-ChatGPT%20%7C%20Codex%20%7C%20Claude%20%7C%20Antigravity-6957a0" alt="Supported package formats"></a>
<a href="https://github.com/himanshu5trpth/quiet-im-sciencing/actions/workflows/checks.yml"><img src="https://github.com/himanshu5trpth/quiet-im-sciencing/actions/workflows/checks.yml/badge.svg" alt="Checks"></a>
</p>

Quiet, I'm Sciencing is an agent skill framework for research and implementation. It turns a question into owned tasks, testable hypotheses, recorded analysis, and checked outputs. Agents share one JSON-LD record. You can inspect the work in a dark, offline HTML dashboard. The short command is `qis`.

## Why it matters

Long tasks lose context. An agent can repeat a search, miss a requirement, or call work complete before inspecting its output. This framework keeps the question, evidence, decisions, and checks connected so another agent or person can follow the work.

- Developers can check a change and the existing behavior it affects.
- Researchers can save predictions, methods, evidence, conclusions, and limitations in one record.
- Students can ask for explanations with worked examples and see the supporting sources.
- General users can see who is doing what, what remains open, and why a result was accepted.

## How it works

![Quick overview of the research and verification workflow](assets/overview.png)

Define the goal and evidence requirements. Assign bounded tasks. Save findings and requests in JSON-LD. Run suitable checks, interpret their results, and export the report and graphs. When evidence changes, reopen the affected work.

![Recorded repository analysis and saved research dashboard](assets/world-model-walkthrough.gif)

*We tested Quiet, I'm Sciencing on [Healthcare World Model Knowledge Graph Explorer](https://github.com/himanshu5trpth/healthcare-world-model-kg), commit `d6fdcaaecd75`. The recording shows an audit of the published graph, evidence links, and counts, with hypothesis plans and recorded outcomes. [Inputs, results, and limitations](case-studies/world-models/README.md).*

## Install

One repository contains the plugin manifests, native skill, CLI, assets, and tests. There are no separate platform downloads.

### Claude

```shell
claude plugin marketplace add himanshu5trpth/quiet-im-sciencing
claude plugin install quiet-im-sciencing@qis
```

Invoke `/quiet-im-sciencing:qis` in hosts that support namespaced plugin skills.

### Antigravity

```shell
agy plugin install https://github.com/himanshu5trpth/quiet-im-sciencing
```

Invoke `/qis` where native skill slash commands are supported.

### ChatGPT / Codex

For Codex CLI:

```shell
codex plugin marketplace add himanshu5trpth/quiet-im-sciencing
codex plugin add quiet-im-sciencing@qis
```

Supported local ChatGPT/Codex clients can also discover the repository marketplace after cloning the project. In ChatGPT web, plugin availability follows the account and workspace plugin directory. A repository command does not install a web plugin into an account by itself.

### Direct Git or ZIP download

```shell
git clone https://github.com/himanshu5trpth/quiet-im-sciencing.git
cd quiet-im-sciencing
python quiet-im-sciencing/scripts/qis.py --help
```

[Download the repository ZIP](https://github.com/himanshu5trpth/quiet-im-sciencing/archive/refs/heads/main.zip). Extract it and run the same Python command. Python 3.10 or later is required. The runtime has no third-party dependencies. The `qis.cmd` launcher works on Windows when its folder is on PATH. On Unix, use `sh ./qis --help` or make the launcher executable before adding it to PATH.

## Quick start

```shell
qis init --goal "Check the evidence for this project"
qis setup --domain "Research review" --scope "Published repository records"
qis agent reviewer --role proof-before-done
qis task "Check the published counts" --owner reviewer --check "Measurement recorded"
qis roles
```

Commands return JSON IDs. Use those IDs for links, checks, messages, hypotheses, and analyses. Global options go before the subcommand. Every subcommand has `--help`.

```shell
qis run-check --cwd PROJECT_DIR TASK_ID CHECK_ID -- python check_counts.py
qis complete TASK_ID
qis export --project PROJECT_DIR
```

The export creates `PROJECT_DIR/quiet-im-sciencing/` with `dashboard.html`, `run.jsonld`, a README, and the logo. Open the HTML file to inspect the saved run.

## Detailed workflow

![Full architecture with agents, shared records, research analysis, checks, and output paths](assets/architecture.png)

### 1. Set the contract

Save the goal, scope, domain terms, expected output, deadline, and budget. Define acceptance checks before work. Single mode selects one module, All selects all eight, and Auto lets the coordinating host choose relevant modules. Deadline changes narrow the work and preserve unresolved questions.

### 2. Coordinate through JSON-LD

Each task has an owner, dependencies, and checks. Agents inspect the shared file before asking whether work is done or records connect. Sources, findings, requests, replies, decisions, and evidence retain stable IDs.

Native host notifications carry the file path and message ID. Delivery receipts and recipient acknowledgement are separate records. The host supplies model execution, native agents, and messaging tools. Hosts without those tools use a labelled sequential or polling workflow.

### 3. Plan, test, and interpret hypotheses

A hypothesis links to a claim and sources. Its plan records a prediction, method, acceptance criterion, falsifier, and checks. Its states are proposed, planned, tested, and then supported, contradicted, or inconclusive.

An analysis records the question, method, inputs, comparisons, assumptions, findings, limitations, and execution evidence. A successful measurement does not automatically support the hypothesis. For example, a command can run correctly and report missing links, contradicting an all-links-resolve hypothesis.

Outcomes require matching completed analyses and executed checks. New plans require new measurements. Changed evidence reopens affected analyses and conclusions. See the [research record commands](quiet-im-sciencing/references/research-records.md).

### 4. Check completion and inspect the output

`run-check` saves command output, exit status, timestamps, and a digest. A timeout or failed command leaves the check failed. A concurrent workspace change makes the result pending for review. Completion checks cover requirements, dependencies, requests, disagreements, and required permissions.

The dashboard includes a hypergraph, work map, agents, tasks, checks, inboxes, evidence, hypotheses, analysis, and timeline. Each tab has a plain explanation. Hyperedges connect member sets rather than replacing group relationships with pairwise links. Save and load graph layouts without changing the research records.

## Agent roles

| Role | Job | Example |
| --- | --- | --- |
| Proof Checker | Checks results before completion | Reads the saved test output before closing a fix |
| Penny Pincher | Avoids repeated work and excess context | Reads the needed function instead of loading the whole repository again |
| Finish Line | Finds work left unfinished | Creates the missing export before stopping |
| Fact Detective | Checks claims against sources | Opens the cited paper and checks its exact passage |
| Memory Keeper | Saves goals and constraints | Preserves the agreed scope across a handoff |
| Paper Builder | Turns a method into code | Implements one algorithm step and checks a small input |
| Plain Speaker | Explains ideas in simple words | Explains a hyperedge as a group of related records |
| Change Watch | Checks old behavior after a change | Tests valid input after fixing an error case |

Run `qis roles` for descriptions and examples. A role is an assignment, not a claim that a model was launched or that a reviewer is independent.

## Verification and scope

The tests cover state integrity, concurrent writes, evidence gates, notifications, research transitions, changed evidence, exports, and dashboard behavior. CI runs Python tests on Windows and Linux plus the JavaScript dashboard harness. [Repository audit records](case-studies/world-models/README.md) identify the exact checked inputs and results.

Evidence and approval references are audit records. The framework checks their structure and captured execution, while the host and reviewer judge whether a method and conclusion are appropriate. A linked source can still be wrong. Budget and deadline settings guide planning rather than enforce provider spending. Optional human checkpoints can be disabled, while required permissions and essential input still block the affected task.

## License

MIT. Copyright 2026 Himanshu Tripathi.
