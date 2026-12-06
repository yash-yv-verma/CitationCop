# Experiment result summaries

**Canonical SciFact Claude run = v2.** Ignore `*_v1*` for the report/poster.

| File | Use |
| --- | --- |
| `scifact_claude_comparison_v2.json` | Main metrics + paired bootstrap |
| `scifact_claude_frozen_v2.json` | Code/prompt hashes for the v2 repair |
| `scifact_claude_error_examples_v2.json` | Disagreements + false accepts |
| `test_direct_v2.meta.json` / `test_atomic_v2.meta.json` | Model, n, F1, notes |
| `*_v1*` | Old run with ValidationErrors; history only |

Predictions: `runs/scifact_claude/` (gitignored).

Varada write-ups: `../varada/`.

```bash
python scripts/check_experiment.py
```
