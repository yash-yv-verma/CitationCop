# Varada — poster / report pack

Start here. Use **v2** numbers only.

| File | What it is |
| --- | --- |
| `poster_edit_guide_varada.md` | How to update the existing poster (sections, table, copy) |
| `handoff_varada.md` | Full results write-up and tables |
| `poster_audit.md` | What not to overclaim; Q&A traps |
| `REPRODUCE.md` | How to verify or rerun (optional) |
| `results/` | Metric JSON for the SciFact Claude run |

In `results/`:

| File | What it is |
| --- | --- |
| `scifact_claude_comparison_v2.json` | Main scores + CI |
| `scifact_claude_frozen_v2.json` | Code/prompt hashes |
| `scifact_claude_error_examples_v2.json` | Hard cases / false accepts |
| `test_direct_v2.meta.json` | Direct-run meta |
| `test_atomic_v2.meta.json` | Atomic-run meta |
| `manifest_v2.json` | File checksums |
| `README.md` | Short note on this folder |

Poster table to print: Direct F1 **0.750**, Atomic F1 **0.757**, false accept **1.4%**, CI **[−0.021, 0.031]**.

Ignore anything labeled v1. Ignore the empty paper-audit PDF (no sources attached).
