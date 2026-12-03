# Evidence behind the workflow

These sources informed the module design. They do not establish effectiveness on all models or tasks.

| Key | Source | Applied principle and scope |
| --- | --- | --- |
| R01 | [PRISMA-S](https://pmc.ncbi.nlm.nih.gov/articles/PMC7839230/) | Record searches and restrictions. This is reporting guidance, not a guarantee of coverage. |
| R02 | [Cochrane rapid-review guidance](https://www.bmj.com/content/384/bmj-2023-076335) | Adapt scope under constraints and report limitations. Clinical methods need judgment when applied to engineering. |
| R03 | [Why Do Multi-Agent LLM Systems Fail?](https://arxiv.org/html/2503.13657v3) | Track roles, messages, repeated work, verification, and termination. Findings depend on the systems studied. |
| R04 | [Self-correction survey](https://aclanthology.org/2024.tacl-1.78/) | Prefer reliable external feedback over unsupported self-critique. The review is bounded by its publication date. |
| R05 | [Lost in the Middle](https://arxiv.org/abs/2307.03172) | Retrieve relevant evidence and preserve critical constraints. Studied models do not establish current-model effect sizes. |
| R06 | [LLMLingua](https://www.microsoft.com/en-us/research/project/llmlingua/) | Reduce redundant context only with quality checks. Verbal instructions do not implement learned prompt compression. |
| R07 | [Context engineering](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents) | Keep durable notes and retrieve detail on demand. This is vendor engineering guidance. |
| R08 | [Building effective agents](https://www.anthropic.com/research/building-effective-agents) | Start with simple workflows and add delegation when useful. Recheck current APIs. |
| R09 | [SWE-bench](https://arxiv.org/abs/2310.06770) | Evaluate repository behavior with executable checks. Tests are incomplete oracles. |
| R10 | [JSON-LD 1.1](https://www.w3.org/TR/json-ld11/) | Use stable IDs and explicit linked-data terms. Serialization does not provide scheduling. |
| R11 | [Bubble Sets](https://pubmed.ncbi.nlm.nih.gov/19834166/) | Show set membership over a spatial layout. The dashboard uses its own mesh and region rendering. |
| R12 | [PROV-O](https://www.w3.org/TR/prov-o/) | Preserve source and transformation provenance. A record does not authenticate an observation. |

Additional sources include [ML reproducibility guidance](https://www.jmlr.org/papers/v22/20-303.html), [FActScore](https://aclanthology.org/2023.emnlp-main.741/), [scientific computing practices](https://pmc.ncbi.nlm.nih.gov/articles/PMC5480810/), and [How People Learn II](https://www.nationalacademies.org/read/24783/chapter/7).

Use claim records, original-source passages, observable outcomes, and held-out evaluations. Do not infer factuality from agent agreement or correctness from runtime alone.
