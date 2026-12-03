# CLI guide

Run `python scripts/qis.py --help` from the skill directory. Distribution launchers expose `qis` when their directory is on PATH and Python is available.

Put global options before the subcommand. Commands return structured JSON by default.

```shell
qis --state workspace.jsonld init --goal "Compare and implement a parser"
qis --state workspace.jsonld task "Fix parser" --owner builder --check "Malformed input rejected"
qis --state workspace.jsonld check TASK_ID CHECK_ID --status passed --evidence tests.log --summary "Observed exit 0"
qis --state workspace.jsonld complete TASK_ID
qis --state workspace.jsonld --output exported-dashboard.html export
qis --state workspace.jsonld export --project MY_PROJECT
```

Replace IDs with the actual values returned by the runtime. A reported evidence location is an audit record. Inspect the artifact before accepting it as proof.

The project export creates `MY_PROJECT/quiet-im-sciencing/dashboard.html`, `run.jsonld`, `README.md`, and `assets/logo.png`. The dashboard uses dark mode and explains each tab. With no `--project` or `--output`, the named folder is created beside the workspace. Use explicit `--output` for a single HTML file.

Run `qis roles` to list agent role names. Use `agent NAME --role MODULE` to assign one. Read `roles.md` for the mapping.

```shell
qis send --sender lead --recipient worker --body "Check the parser" --task TASK_ID
qis inbox worker
qis ack MESSAGE_ID --agent worker
qis work MESSAGE_ID --agent worker
qis reply MESSAGE_ID --agent worker --body "Check complete. See tests.log."
qis notifications --retry
```

The final command records a bounded dispatch request. The host coordinator must send the notification through an available messaging API. It does not contact or awaken an agent by itself.

```shell
qis config --mode single --module proof-before-done --human-checkpoints off
qis config --budget-usd 2 --deadline 2026-12-03T10:00:00+00:00
qis invalidate TASK_ID --reason "Artifact changed after the check"
qis validate
qis --dry-run task "Explore an alternative" --owner researcher --check "Evidence recorded"
```

Budget and deadline fields guide planning. They do not enforce provider spending. Disabled optional checkpoints do not grant permissions or supply essential input.

Other commands register agents, sources, claims, hyperedges, notes, disagreements, and checkpoints. Use each subcommand with `--help` for its actual options.

For executable checks and native delivery, read `host-adapters.md`.

```shell
qis setup --domain "Data validation" --scope "Local JSON files" --term schema --term parser
qis entity "Preserve all fields" --kind Requirement --body "Repairs must preserve valid input fields"
qis query "schema preserving repair" --provider "Official documentation" --access full-text --restrictions "English only"
qis handoff
```

`entity` records concepts, requirements, files, changes, decisions, hypotheses, experiments, and rules. Use `--ref` to link existing records and `--task` to associate a task. These records do not become verified facts merely because they were saved.

`query` records an actual search and its access level. `handoff` returns current scope, configuration, open tasks, unresolved checks, requests, decisions, and blockers without changing state.

Global options include `--help`, `--version`, `--state`, `--output`, `--format json|text`, `--verbose`, and `--dry-run`. The `config` subcommand stores run settings.
