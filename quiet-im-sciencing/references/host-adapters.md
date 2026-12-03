# Host notification handoff

The CLI provides persistent messages and delivery packets. The coordinating host agent supplies the actual native messaging call. Keep storage, delivery, and acknowledgement separate.

## Dispatch sequence

1. Obtain the real native agent ID from a supported host delegation tool.
2. Register the binding with `agent worker --host codex --host-id ACTUAL_ID`.
3. Queue the request with `send`. Keep its message ID.
4. Run `dispatch --agent worker`. Inspect `hostAgentId` and `body`.
5. Call the actual host messaging tool with the message ID, workspace path, and request. In the tested Codex host, this was `collaboration.send_message`.
6. Record the observed tool result with `delivery MESSAGE_ID --status delivered --receipt REFERENCE`. Record a failed call with `--status failed`.
7. The recipient runs `ack MESSAGE_ID --agent worker`, then `work` and `reply` as appropriate.

Delivery records support duplicate receipt references and late acknowledgement races. A receipt cannot claim two different outcomes. Retrying delivery never replaces the logical message ID.

The receipt is an audit record. The runtime cannot authenticate arbitrary text entered as a receipt. Preserve actual host tool output and let a verifier inspect it.

## Capability boundaries

| Host | Implemented handoff | Observed status |
| --- | --- | --- |
| Codex with collaboration tools | Register native ID, send packet through native tool, record receipt, acknowledge and reply through CLI | Exercised in development |
| Claude with native team messaging | Same packet and receipt protocol through available native tools | Not exercised in this environment |
| Agy with native team messaging | Same packet and receipt protocol through available native tools | Not exercised in this environment |
| Host without native messaging | Read inbox at work boundaries and report polling-only mode | Supported fallback, no wake-up claim |

Do not invent tool names or install a background service to simulate unsupported delivery. A skills-only plugin cannot grant its host a missing capability.

`notifications --retry` is the legacy manual attempt ledger. Prefer `dispatch` followed by a real host call and `delivery`. Do not count both for the same host call.

## Executed checks

Use `run-check` when a check is executable. It runs a command without shell interpolation, saves output, exit code, timestamps, and a digest, and marks only an observed successful result passed. A timeout or nonzero exit fails the check. A workspace change during execution leaves the result pending for a rerun.

```shell
qis run-check --cwd PROJECT_DIR --timeout 60 TASK_ID CHECK_ID -- python -m unittest discover -s tests
```

Place `--cwd` and `--timeout` before task IDs. Tokens after those IDs form the command remainder. Check commands run with the current host permissions. Check execution is blocked by required task permission or unresolved checkpoints.

Command arguments and output are saved in the run evidence. Choose commands appropriate for the project. The runtime does not inspect whether every assertion in a test is scientifically sufficient.
