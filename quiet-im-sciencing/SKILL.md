---
name: quiet-im-sciencing
description: Coordinate evidence-backed research and implementation with task acceptance checks, agent inboxes, persistent context, and an offline hypergraph dashboard. Use for complex research, research-to-code work, long projects, completion audits, or explicit Quiet, I'm Sciencing requests. Avoid activating the full workflow for simple questions or discussion-only requests.
---

# Quiet, I'm Sciencing

Bring receipts. Keep the Done button out of reach until the checks pass.

## Choose the mode

Honor discussion-only requests. Do not create project files until work is authorized.
Use **Auto** by default. Load relevant modules from `references/modules.md` and record the selection.
Use **Single** for one named module. Use **All** for all eight modules.
Proof Before Done and user requirements override Token Saver when their goals conflict.
Instructions cannot override host permissions or guarantee model compliance.

## Establish the work contract

1. Read project instructions and existing records before proposing changes.
2. Discover answers from authorized files before asking the user.
3. Establish goal, scope, outputs, acceptance checks, domain concepts, evidence, deadline, budget, and tools.
4. Ask only for information that blocks the next step. Reuse existing authorization.
5. Initialize the ontology with explicit unknown fields. Distinguish unknown, confirmed empty, and not applicable.
6. Define required checks before implementation. Record later changes with a reason. Do not weaken checks to finish.

Run `python scripts/qis.py --help` for the bundled runtime. Resolve paths from this skill directory.
Initialize a project state outside the plugin installation directory. Store no credentials in state.
The runtime does not call a model or perform research itself. The host agent executes the workflow.

## Coordinate the work

Use one coordinator and bounded task agents when the host supports agents and the task benefits from delegation.
Assign one owner, dependencies, expected output, evidence, budget, and stop conditions to each task.
Use `references/roles.md` for the eight role names. Assign roles with `agent --role`. Registering a role does not launch an agent.
When native agents are unavailable, label sequential role execution. Do not invent independent agent runs.
Read `references/coordination.md` before using multiple agents.
Read `references/host-adapters.md` for native dispatch, receipts, and executable checks.
Agents submit updates through the CLI. Do not overwrite the JSON-LD file by hand during concurrent work.
Treat the live JSON-LD file as the shared source of communication and recorded status. Before asking whether work is done or records are connected, inspect its tasks, checks, messages, references, and hyperedge member lists.
Read the file again when another agent updates it. A dashboard export is a snapshot and may be older.
Use host notifications to send the workspace path and message ID. Keep the request, evidence, and reply in JSON-LD. If records are missing or unclear, record a question instead of guessing.
Preserve request and reply IDs. Check inboxes before starting work, after tool batches, and before completion.
Dispatch pending notifications through the host messaging API. Record delivery separately from acknowledgement.
If the host has no messaging API, report polling-only delivery. A file does not awaken a sleeping agent.

## Research and adapt

Read `references/research-protocol.md` for research or paper implementation tasks.
Read `references/research-records.md` before recording hypotheses or analyses.
Save a test plan before execution. Link completed analyses to observed checks, findings, and limits.
Read `references/research-records.md` before recording hypotheses or analyses.
Save a test plan before execution. Link completed analyses to observed checks, findings, and limits.
Keep sources, precise evidence locations, limitations, contradictory findings, and search history.
Distinguish observed findings, engineering deductions, assumptions, and proposed hypotheses.
Under a deadline, narrow breadth and record omissions. Preserve evidence integrity and required checks.
Pause with a checkpoint when the budget expires. Do not relabel unfinished work as successful.

## Verify and finish

Inspect the actual output. Run checks suited to the task and affected existing behavior.
Use `run-check` to capture executable outcomes. Manual evidence remains a reported observation.
Use external feedback to guide repairs. Reopen affected tasks when supporting evidence changes.
If retries show no new progress, change the method, isolate the cause, or report a blocker.
Resolve required dependencies, inbox requests, acceptance checks, and disagreements before marking tasks complete.
When human checkpoints are off, follow the agreed defaults and record uncertainty.
Required permission or essential missing input still blocks the affected task.

Export the bundled dashboard with the CLI. It is an interactive snapshot, not a live monitor.
Use `export --project PROJECT_DIR` to create a `quiet-im-sciencing` folder in the user project. Keep the dashboard, run data, README, and logo there. With no output option, export beside the workspace in that named subfolder.
Inspect timestamps and graph membership. Show multi-member hyperedges as regions or meshes, never as a disguised pairwise graph.
Report what changed, passed checks, remaining gaps, and artifact paths. Cite evidence for completion claims.
Read `references/acceptance.md` before the final report. Read `references/cli.md` for command examples.

## Reference map

- `references/modules.md` defines all eight modules and loading triggers.
- `references/research-protocol.md` defines full, standard, and deadline research.
- `references/coordination.md` defines state, messages, notifications, and hypergraphs.
- `references/acceptance.md` defines evidence requirements and evaluation.
- `references/host-adapters.md` defines native notification handoff and executed check records.
- `references/roles.md` lists role names and assignment commands.
- `references/evidence-guide.md` links the research basis and its limits.

- `references/research-records.md` defines hypothesis plans, analysis records, and evidence invalidation.

- `references/research-records.md` defines hypothesis plans, analysis records, and evidence invalidation.
