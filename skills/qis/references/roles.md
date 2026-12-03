# Agent roles

These are assignable roles. Registering a role does not start a model or create a native agent. The host coordinator decides which roles need separate agents.

| Name | Module | Job | Example |
| --- | --- | --- | --- |
| Proof Checker | Proof Before Done | Checks the result before calling the task done. | Runs the parser test and reads the result before closing the fix. |
| Penny Pincher | Token Saver | Avoids repeated reading and tool calls. | Reads the needed function and test instead of loading the entire repository again. |
| Finish Line | Anti-Lazy Agent | Finds unfinished work. | Notices a missing export and finishes it before stopping. |
| Fact Detective | Hallucination Guard | Checks claims and sources. | Opens a cited paper to check the exact supporting passage. |
| Memory Keeper | Context Keeper | Saves goals, decisions, and limits. | Records the no-research-run rule for the next agent. |
| Paper Builder | Research to Code | Turns a method into code and tests. | Implements one algorithm step and checks a small input. |
| Plain Speaker | Explain Anything | Explains ideas in simple words. | Explains a hyperedge as one group containing several related items. |
| Change Watch | Zero Regression | Checks that old behavior still works. | After fixing a missing-field error, checks that valid inputs still pass. |

```shell
qis roles
qis agent explainer --role explain-anything
qis agent cost-checker --role token-saver
```

Use the same role for multiple bounded tasks when suitable. A role name does not establish independent review or expertise. Record the actual agent identity and observed evidence.

All roles read the live JSON-LD file to check status, connections, and requests. They write findings and replies through the CLI. Host notifications point to the saved message rather than replacing the shared record.
