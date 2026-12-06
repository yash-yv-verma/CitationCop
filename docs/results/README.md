# Experiment result summaries (safe to share with Varada)

**Canonical SciFact Claude run = v2.** Ignore `*_v1*` figures for the report/poster.

| File | Use |
| --- | --- |
| `scifact_claude_comparison_v2.json` | Main metrics + paired bootstrap |
| `scifact_claude_frozen_v2.json` | Code/prompt hashes for the v2 repair |
| `scifact_claude_error_examples_v2.json` | Disagreements + false accepts for write-up |
| `test_direct_v2.meta.json` / `test_atomic_v2.meta.json` | Model, n, F1, notes |
| `*_v1*` | Superseded (had ValidationErrors). Keep only for history. |

Full prediction JSONL files are **not** here; they live locally in `runs/scifact_claude/` (gitignored).

Narrative: `../handoff_varada.md`, `../poster_audit.md`, `../experiment_plan.md`.

Offline verify (no API):

```bash
python scripts/check_experiment.py
```
