# WorldModels repository check

We tested Quiet, I'm Sciencing on [Healthcare World Model Knowledge Graph Explorer](https://github.com/himanshu5trpth/healthcare-world-model-kg), commit `d6fdcaaecd75c997ac03553ca3caf96092331694`.

The question was whether the published graph and architecture evidence matched the repository's structural claims. Three hypothesis plans were saved before execution. An analysis linked their measured results, sources, comparisons, assumptions, and limitations. All three hypotheses were supported within this scope.

| Measurement | Result |
| --- | ---: |
| Nodes / unique node IDs | 40,324 / 40,324 |
| Edges / unique edge IDs | 100,905 / 100,905 |
| Missing graph endpoints | 0 |
| Architecture components | 15 |
| Architecture node / edge references | 1,327 / 1,057 |
| Missing architecture node / edge references | 0 / 0 |
| Published totals and snapshot hash | Match |

The existing repository publication tests also passed. The commands and their captured outputs are in [executions.json](executions.json). [audit.json](audit.json) contains the measurements and input SHA-256 hashes. [research-records.jsonld](research-records.jsonld) contains the hypotheses, plans, analysis, and multi-member relation. It is a publication excerpt, not a resumable workspace.

## Repeat the measurements

```sh
git clone https://github.com/himanshu5trpth/healthcare-world-model-kg.git
git -C healthcare-world-model-kg checkout d6fdcaaecd75c997ac03553ca3caf96092331694
python audit_world_model_repo.py healthcare-world-model-kg --output audit.json
cd healthcare-world-model-kg
python -m unittest discover -s tools -p "test_*.py" -v
```

The audit uses Python's standard library. Compare the input hashes before comparing measurements. A successful measurement command can still measure a false hypothesis; the recorded analysis determines the outcome.

## Interpretation and next steps

Keep ID checks in publication CI. Show source-access and evidence limits beside research claims. Separate structural graph validity from scientific support.

ID resolution and counts establish structural consistency. They do not establish factual truth, exhaustive literature coverage, or clinical effectiveness. We did not re-evaluate source papers or run clinical experiments. The recording shows captured commands and saved research state. One host performed the work using named roles; registration did not launch independent model processes.
