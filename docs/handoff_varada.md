# Handoff for Varada — SciFact live results (Claude Sonnet 5.5)

**Canonical results = v2** (all ValidationErrors repaired; 0 errors). See also `docs/poster_audit.md` before printing the poster, and `docs/REPRODUCE.md` / `python scripts/check_experiment.py` to verify or rerun.

Raw prediction files: `runs/scifact_claude/test_*_v2.jsonl` (gitignored). Summaries: `docs/results/`.

## Send / print checklist (do this once)

**Send Varada the folder `docs/varada/`** (copy of this pack). Index: `docs/varada/README.md`.

**Do not send as “results”:** the empty paper audit PDF (all unmapped / zeros), old `*_v1*` tables, or the offline 24-case diagnostic numbers.

**Poster must show (minimum):**
| Line | Copy exactly |
| --- | --- |
| Setup | SciFact-adapted test, n=225, Claude Sonnet 5.5, fixed abstracts, paper-disjoint split |
| Direct | macro-F1 **0.750**, false accept **1.4%** |
| Atomic | macro-F1 **0.757**, false accept **1.4%** |
| CI | paired Δ **+0.007**, 95% CI **[−0.021, 0.031]** (includes 0) |
| Footnote | Not official SciFact leaderboard; `partial` counted incorrect for primary F1 |

**Integrity (rechecked 2026-12-06):** metrics in this doc match recomputation from `test_*_v2.jsonl`. Agreement 149 / 5 / 4 / 67; FA IDs shared; 13/225 multi-atom. Only post-experiment drift vs freeze is UI copy in `agents.py` — **does not change these numbers; do not rerun for the poster.**

## One-paragraph takeaway (safe to paste / adapt)

On a paper-disjoint SciFact adaptation (225 fixed claim–abstract pairs; Claude Sonnet 5.5; identical evidence), atomic verification and a strong direct judge both reach solid claim-support accuracy (macro-F1 **0.757** vs **0.750**) with a very low false-acceptance rate (**1.4%**; ~**95%** precision when predicting supported). A paper-grouped bootstrap 95% CI for the paired difference includes zero (**[−0.021, 0.031]**), so we **do not** claim a statistically significant win for decomposition. Most SciFact claims are already atomic (only 13/225 were split). Both methods often emit `partial` when abstracts underspecify a clause of a gold-supported claim; treating `partial` as non-acceptance yields secondary macro-F1 **0.732** (direct) and **0.740** (atomic). Support-score ranking AUROC is ≈ **0.90–0.92**. These are fixed-evidence claim verification results, not full-manuscript citation-audit accuracy and not SciCiteVal.

## What was measured

| Item | Choice |
| --- | --- |
| Hypothesis | Does atomic decomposition beat a **strong** direct LLM judge under identical model/evidence? |
| Model | `claude-sonnet-5-5` (`--provider anthropic`) |
| Data | SciFact labelled train+dev → connected-source split seed 42 → **test n=225** (115 paper groups) |
| Evidence | Full abstract frozen per pair |
| Methods | `direct`, `atomic` (`direct_review` skipped for budget) |
| Primary metrics | 3-class macro-F1; false-acceptance rate |
| Freeze | `docs/results/scifact_claude_frozen_v2.json` (quote-normalization repair) |

**Not claimed:** SciCiteVal, CiteWorth, CitationR, user study, calibrated probabilities.

## Main numbers (test set, v2)

| Method | Macro-F1 | False accept | Coverage* | Binary F1 | Partial→insuff. F1 | AUROC | Errors |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Direct | **0.750** | **1.4%** | 0.809 | 0.657 | 0.732 | 0.899 | **0** |
| Atomic | **0.757** | **1.4%** | 0.804 | 0.696 | 0.740 | 0.919 | **0** |

\*Coverage = share of predictions in {supported, contradicted, insufficient}. `partial` reduces coverage by design.

**Paired Δ macro-F1 (atomic − direct):** +0.007, 95% CI **[−0.021, 0.031]**.

### Per-class F1

| Class | Direct F1 (n) | Atomic F1 (n) |
| --- | --- | --- |
| supported | 0.656 (86) | **0.696** (86) |
| contradicted | **0.796** (42) | 0.778 (42) |
| insufficient | **0.798** (97) | 0.796 (97) |

### Exact-label agreement with gold

- Both correct: 149  
- Atomic only correct: 5  
- Direct only correct: 4  
- Both wrong: 67  

### Confusion highlights

Both methods predict **`partial` often on gold-supported** claims (~30+/86). SciFact has no partial gold label, so those hurt primary macro-F1. This is expected under thin abstracts and should be explained, not hidden.

False accepts (predicted supported, gold not): **2** shared IDs — `scifact_105_36606083`, `scifact_1407_29863668`. Inspect before Q&A (`docs/poster_audit.md`).

Only **13/225** atomic runs produced more than one atom.

## Pilot + repair note

- 5-example **dev** pilot before freeze looked clean.  
- v1 test had 9/7 ValidationErrors because Claude sometimes returned quote field `id` instead of / as well as `evidence_id`.  
- Code now normalizes that; failed rows were re-scored from cache (**$0** extra); v2 has **0 errors**. Disclose as a schema-hardening fix, not prompt tuning on test labels.

## How this maps to Create / Trace / Repair

| Story | Evaluated here? |
| --- | --- |
| Trace / Check (direct vs atomic) | **Yes — main table** |
| Create / missing citations | App only (CIT001/CIT008) |
| Unnecessary citations | App only (CIT011) |
| Repair / Suggest | App + analysis panel; no user study |
| Parse | Deterministic; UI inventory |

## Poster (read `docs/poster_audit.md` first)

Big numbers: **FA 1.4%**, macro-F1 **0.75 / 0.76**, CI includes 0.  
Footnote: adapted SciFact split; partial counted incorrect for primary F1.

## Files

| File | Purpose |
| --- | --- |
| `docs/handoff_varada.md` | This document |
| `docs/REPRODUCE.md` | How to verify offline or rerun live |
| `scripts/check_experiment.py` | One-command offline integrity check |
| `docs/results/manifest_v2.json` | SHA-256s of canonical artifacts |
| `docs/poster_audit.md` | Q&A / overclaim risks |
| `docs/results/scifact_claude_comparison_v2.json` | Full metrics + bootstrap |
| `docs/results/scifact_claude_frozen_v2.json` | Reproducibility hashes |
| `docs/experiment_plan.md` / `prompt_review.md` | Design decisions |
| `runs/scifact_claude/test_*_v2.jsonl` | Full predictions (local) |

## Reproduce

```bash
python -m evaluation.analyze \
  --run direct=runs/scifact_claude/test_direct_v2.jsonl \
  --run atomic=runs/scifact_claude/test_atomic_v2.jsonl \
  --primary direct --output runs/scifact_claude/comparison_v2.json
```

Do not retune prompts against test. New work needs `frozen_v3` + an amendment.

## Report wording guardrails

- “Adapted SciFact fixed-abstract pairs,” not official leaderboard.  
- CI includes zero — **inconclusive** atomic advantage.  
- Software tests ≠ citation accuracy.  
- Support scores ≠ calibrated probabilities.  
- Disclose course AI-assistance policy as required.
