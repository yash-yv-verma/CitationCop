# Poster / report audit (do not look bad)

Audited 2026-12-06 against code, SciFact v2 predictions, freeze manifests, and course handouts.

## Verdict

The experiment is **internally consistent and defensible** if you present it carefully. It will look weak or dishonest if you overclaim “atomic wins,” hide the `partial` mismatch with SciFact, or treat app demos as benchmark accuracy.

**Use `comparison_v2` numbers only** (quote-field normalization recovered all ValidationErrors; 0 errors).

## Canonical numbers (test n=225, Claude Sonnet 5.5)

| Method | Macro-F1 | False accept | Partial→insuff. F1 | Binary F1 | AUROC | Errors |
| --- | --- | --- | --- | --- | --- | --- |
| Direct | **0.750** | **1.4%** | 0.732 | 0.657 | 0.899 | 0 |
| Atomic | **0.757** | **1.4%** | 0.740 | 0.696 | 0.919 | 0 |

Paired Δ (atomic − direct): **+0.007**, 95% CI **[−0.021, +0.031]** → **not significant**.

Binary precision when predicting `supported`: **~95%** (direct 42–45 TP / low FP). That is a strong poster line.

## Integrity checks passed

- Freeze hashes match the code/prompts used for the repaired rows (`frozen_v2_quote_norm`).
- Direct and atomic cover the **same 225 IDs**, gold labels, and paper groups.
- Test split matches `data_eval/split/test.jsonl`; source/lineage disjointness holds across train/dev/test.
- Metrics recomputed independently from `evaluation.metrics` / `analyze` match the comparison JSON.
- Every `supported` / `partial` / `contradicted` verdict has ≥1 validated quote (0/287 missing).
- False accepts: still exactly **2** shared IDs (see below).

## What would make the poster look bad (avoid)

1. **“Atomic significantly improves verification.”**  
   CI includes zero. Say: *small, non-significant gain on this adapted SciFact set*.

2. **Leading with macro-F1 alone.**  
   ~0.75 is fine, but judges will ask about partials. Lead with **low false acceptance (1.4%)** and **~95% precision on supported**, then macro-F1 + CI.

3. **Hiding that ~43–44 predictions are `partial`.**  
   SciFact has no partial gold class. Many gold-`supported` abstracts underspecify a clause; the model often returns `partial` for good reason. Say this out loud; show the remapped F1 as secondary.

4. **Calling this SciCiteVal or “official SciFact.”**  
   It is a **team-adapted fixed-abstract SciFact split** (seed 42). Proposal mentioned SciCiteVal; we did not run it. Don’t imply we did.

5. **Only 13/225 claims split under atomic.**  
   Decomposition rarely fires on SciFact. That explains the tiny Δ. Frame atomic as *tested where applicable*, not as a dramatic system change on this benchmark.

6. **78/84 software tests as “accuracy.”**  
   Tests ≠ citation correctness.

7. **Support score as a calibrated probability.**  
   It is “share of assertions supported.” AUROC ~0.90 is ranking quality, not calibration.

8. **The two false accepts if challenged.**  
   - `scifact_105_36606083` (gold *contradicted*): model finds abstract language about origin firing / termination and marks supported. Debatable / hard SciFact case.  
   - `scifact_1407_29863668` (gold *insufficient*): abstract literally discusses importin-β binding microtubules; gold may disagree with a casual reading. Don’t claim perfect FA=0.

## Code issues found and fixed

| Issue | Risk | Action |
| --- | --- | --- |
| Claude returned quote `id` (sometimes with `evidence_id`) → Pydantic `ValidationError` → 16 errors in v1 | Inflated error rate, weaker F1, looks buggy live | `normalize_verify_payload()`; repaired via cache; **v2 has 0 errors** |
| Ben’s 5-agent PDF/web-search prompts | Out of scope / non-reproducible | Not used; see `prompt_review.md` |
| Heuristic offline F1 ~0.20 on SciFact | Fine as contrast, not a research baseline | Optional appendix only |

## Poster story that holds up under Q&A

1. **Problem:** Real citation can support only half a sentence.  
2. **System:** Parse → Check → Suggest; evidence quotes required.  
3. **Result to put big:** On 225 SciFact claim–abstract pairs, Claude Sonnet 5.5 direct vs atomic — **FA 1.4%**, **macro-F1 0.75 / 0.76**, CI on Δ includes 0.  
4. **Insight:** Atomic helps little here because claims are already atomic; partials show careful abstention under thin abstracts.  
5. **Demo:** AtlasNet UI (synthetic) for Create/Repair — separate from the table.  
6. **Limit:** Abstract-only, adapted split, not full-manuscript audit accuracy.

## Recommended poster table (copy)

```
SciFact-adapted test (n=225, Claude Sonnet 5.5, fixed abstracts)
                Macro-F1   False accept   95% CI (Δ vs direct)
Direct           0.750        1.4%              —
Atomic           0.757        1.4%         [-0.021, 0.031]
```

Footnote: “Paper-disjoint team split; not the official SciFact leaderboard. Partial predictions counted incorrect for primary macro-F1.”

## Files

- Numbers: `docs/results/scifact_claude_comparison_v2.json`
- Narrative handoff: `docs/handoff_varada.md` (tables already v2; use the print checklist at the top)
- Predictions (local): `runs/scifact_claude/test_*_v2.jsonl`

## Enough for a course poster?

Yes, if framed as: working Create/Trace/Repair system + one careful ablation with CI. Lead with FA 1.4% and ~95% precision on “supported,” then F1 and the inconclusive CI. That is enough “juice” for CSE 592; do not dilute with the zero-source paper printout or the old 24-case offline table.
