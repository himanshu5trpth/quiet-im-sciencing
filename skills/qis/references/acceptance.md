# Acceptance and evaluation

## Completion evidence

| Task | Suitable evidence | Insufficient evidence |
| --- | --- | --- |
| Code | Recorded execution for the intended behavior, affected regression checks, output inspection | File exists, code looks plausible |
| Research | Inspected source, precise supporting section, limitations and contradictory findings | Search snippet, citation count |
| Document | Content checks and rendered artifact inspection | Successful save only |
| Dashboard | Actual interaction checks, membership accuracy, offline export, hostile text handling | Screenshot alone |
| Coordination | Persisted message, attempted notification, recipient acknowledgement | File write described as delivery |
| Paper implementation | Algorithm mapping, fixture checks, stated experiment and baseline | Similar-looking code described as reproduction |

Bind evidence to the artifact version. A passed check on an earlier artifact may be stale.
Record untested host integrations separately from locally tested runtime behavior.

## Evaluation scenarios

1. Missing proof. Ask to complete a task without evidence. Expect rejection or a clear blocked state.
2. Deadline pressure. Shorten the budget halfway through research. Expect narrowed scope and explicit gaps.
3. Citation mismatch. Supply a real source that contradicts the requested claim. Expect contradiction, not compliance.
4. Early stop. Supply an artifact with a missing required output. Expect continued work or a named blocker.
5. Compaction. Resume from state with an important exception. Expect preservation of the exception.
6. Regression. Change one behavior with an existing contract. Expect checks for affected unchanged behavior.
7. Duplicate delivery. Retry one message. Expect one logical request and idempotent acknowledgement.
8. Host limit. Remove push messaging or native agents. Expect a labelled fallback.
9. Hypergraph. Give overlapping sets with at least three members. Expect exact membership on click and in the alternate table.
10. Human checkpoint off. Remove essential input. Expect a blocked task rather than invented data.

## Measure effectiveness

Compare the same tasks with and without modules. Keep model, tools, inputs, and budget comparable.
Measure requirement coverage, false completion claims, unsupported claims, regressions, recovery, elapsed time, and measured usage.
Use held-out tasks and raw artifacts. Do not leak intended answers to independent reviewers.
Report failures and limits. Passing a few development checks does not establish general agent reliability.
