# Experiment plan: direct vs. atomic LLM verification on SciFact

Written before any live-model predictions were inspected. Changes after the test split is opened must be recorded as amendments below, with the reason and a rerun policy.

## Hypothesis

Verifying atomic sub-claims separately (`atomic`) improves claim-support classification over a strong direct LLM judge (`direct`) when the model, evidence and output schema are identical. A negative or inconclusive result is acceptable and will be reported as such. `direct_review` (direct judge plus one self-review pass) is an additional-compute comparator.

## Data

- SciFact (Wadden et al., 2020), official release `data.tar.gz`, labelled `claims_train.jsonl` and `claims_dev.jsonl` plus `corpus.jsonl`. The hidden-label test file is not used. Data is kept locally under `data_raw/` and `data_eval/` and is not committed.
- `evaluation.prepare_scifact` creates one fixed-evidence example per claim/abstract pair: SUPPORT -> `supported`, CONTRADICT -> `contradicted`, cited abstract without rationale -> `insufficient`. Pairs with conflicting rationale labels are excluded by the adapter. This is not the official document-retrieval task or the official split.
- The two prepared files are concatenated (1,216 pairs) and re-split with `evaluation.split --seed 42`, which keeps every pair sharing a source paper or claim lineage in one split.

| Split | Pairs | Independent paper groups | supported | contradicted | insufficient |
| --- | --- | --- | --- | --- | --- |
| train | 742 | 347 | 328 | 177 | 237 |
| dev | 249 | 115 | 94 | 46 | 109 |
| test | 225 | 115 | 86 | 42 | 97 |

## Model and methods

- Primary live model: Anthropic Claude Sonnet 5.5 via `--provider anthropic` (`claude-sonnet-5-5`). Gemini is backup; OpenAI is unused until 429/billing clears. Exact model ID and usage are recorded in each run's `.meta.json`.
- All methods receive the same full abstract as a single evidence passage, the same `verify.txt` instructions and the same JSON schema with exact-quote validation.
- `direct`: one call with `verify.txt` + `direct.txt` on the whole claim (strong baseline; must not be a weak yes/no judge).
- `atomic`: `decompose.txt` call, then one `verify.txt` call per atom, combined with the existing `aggregate()` rule. Guard fallbacks return the intact claim.
- `direct_review`: optional extra-compute comparator; skip on the first full pass if budget is tight.
- Ben's PDF/web-search chat agents are **not** part of this experiment (see `docs/prompt_review.md`). Parsing stays deterministic; evidence stays fixed.
- No prompt, guard, aggregation or validator change is made after the test split is opened.

## Metrics

SciFact has no `partial` gold class, so the label convention is fixed now:

- **Primary:** three-label macro-F1 over `supported, contradicted, insufficient`, computed by `evaluation.metrics --labels supported,contradicted,insufficient`. A `partial`, `error` or `not_assessed` prediction counts as incorrect.
- **Primary:** false-acceptance rate, the share of gold non-supported pairs predicted `supported`.
- **Secondary:** the same macro-F1 with `partial` mapped to `insufficient` (a partially supported SciFact claim is not supported as a whole), binary acceptance precision/recall (`supported` vs. everything else), coverage, error count, atomic fallback rate and mean atoms per claim, calls, tokens and latency.
- **Uncertainty:** 2,000 paired bootstrap resamples over connected paper groups, seed 42, reporting the 95% interval of the atomic-minus-direct macro-F1 difference.

## Procedure

1. Pilot each method on the first 5 dev pairs; inspect raw outputs and logged usage.
2. Run all three methods on the dev split for development inspection only. Prompt changes, if any, are made here and justified by dev errors.
3. Freeze with `evaluation.freeze --output runs/frozen_v1.json`.
4. Run each method once on the test split, in fixed shards if per-run call caps require it. Failed calls remain `error` rows; reruns may only reuse the response cache to complete transport failures and must be recorded below.
5. Compute metrics, then do an error analysis on a sample of disagreements between methods.

## Amendments

1. 2026-12-06 — Locked primary model to Claude Sonnet 5.5; strengthened prompts in place (schemas unchanged); rejected Ben's five-agent PDF/web-search design for the graded comparison.
2. 2026-12-06 — After a 5-example dev pilot, froze `runs/scifact_claude/frozen_v1.json` and ran test `direct` and `atomic` once each (no `direct_review`). Results and Varada handoff: `docs/varada/handoff_varada.md` and `docs/results/`.
3. 2026-12-06 — Quote-field normalization (`id`→`evidence_id`) repaired ValidationErrors on cached failed rows only; canonical results are **v2** (`comparison_v2`, `frozen_v2_quote_norm`). Poster audit: `docs/varada/poster_audit.md`.
4. 2026-12-06 — Added `scripts/check_experiment.py` and `docs/REPRODUCE.md` so Varada/Yash can offline-verify or live-rerun without guessing paths.
