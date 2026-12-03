# Hypothesis and analysis commands

Use these records for testable ideas. Keep an exploratory idea separate from an observed result.

```shell
qis source "Published counts" --location SOURCE_URL --locator "counts section"
qis claim "All graph links resolve" --source SOURCE_ID
qis hypothesis "Resolvable links" --statement "No graph endpoint is missing" --claim CLAIM_ID --source SOURCE_ID
qis plan-test HYPOTHESIS_ID --prediction "Missing count is zero" --method "Resolve every endpoint ID" --criterion "Zero missing IDs supports the claim" --falsifier "One or more missing IDs contradicts the claim" --check CHECK_ID
qis run-check --cwd PROJECT_DIR TASK_ID CHECK_ID -- python measure_links.py
qis mark-tested HYPOTHESIS_ID
```

The plan is saved before the measurement. Replacing the plan requires a later execution. Manually entering a passed status cannot establish a tested hypothesis.

```shell
qis analysis "Do links resolve?" --method "Compare missing IDs with zero" --input SOURCE_ID --source SOURCE_ID --comparison "Measured count versus zero" --hypothesis HYPOTHESIS_ID --claim CLAIM_ID --check CHECK_ID --finding "State the measured result" --limitation "This checks structure, not scientific truth"
qis finish-analysis ANALYSIS_ID
qis conclude HYPOTHESIS_ID --analysis ANALYSIS_ID --outcome supported --reason "Explain how the observation meets the planned criterion"
qis research
```

Choose supported, contradicted, or inconclusive based on the observations and scope. A command can exit zero while its measurement contradicts the hypothesis. Completed analysis requires inputs, findings, limitations, matching claim links, and executed check evidence.

```shell
qis amend-analysis ANALYSIS_ID --reason "Scope changed" --finding "Revised interpretation"
qis invalidate TASK_ID --reason "Input files changed"
```

Amendments keep history. Changed checks reopen affected conclusions and analyses. The dashboard shows current states and saved event history, while `research` returns the records without changing them.
