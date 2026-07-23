# Evaluation spine

The module's evaluation set is not written at the end — it is **grown weekly**.

| Week | What happens here |
|---|---|
| 3 | `v1.jsonl` is created: the prompt-technique checklist becomes machine-readable cases |
| 6 | `v2.jsonl` adds retrieval cases (retrieval hit, answer correctness, citation correctness) |
| 7–10 | Planning, multi-agent, oversight and adversarial cases are appended |
| 11 | The suite is consolidated and **frozen**, and CI gates on pass thresholds |

Rules: one case per line (JSONL); every case carries an `id`, an `input`, and an
expected property; and a case is never silently deleted — if it stops being
relevant, mark it and say why in your memo.
