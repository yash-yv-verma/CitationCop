# Prompt and agent review (Ben's draft vs CitationCop)

Reviewed against: Ben's `Agent_Framework_and_Prompts.md`, the CSE 592 proposal, the implementation blueprint, the final-report draft, and the running app (`ParseAgent` → `CheckAgent` → `SuggestAgent`).

## Verdict in one sentence

Ben's draft is a useful **manual ChatGPT/Claude workflow** for reading one PDF with web search. It is **not** the CitationCop research system, and adopting it wholesale would break the proposal's evaluation, burn budget, and fight the existing architecture. Keep Ben's *ideas* where they fit; keep the app's *contracts*.

## What the course project actually requires

| Source | Required core |
| --- | --- |
| Proposal | Manuscript + sources → atomic claims → evidence labels (supported / partial / contradicted / insufficient) → placement/swap → missing-citation with evidence gate → human-reviewable repair. Primary eval includes SciCiteVal/SciFact and a strong **direct LLM baseline without decomposition**. |
| Blueprint | Retrieval-first, LLM-second. Exact quotes. No invented references. Do **not** build multi-agent orchestration until a measured pipeline exists. Do not treat topical relevance as support. |
| Final report draft | Honest that the live hypothesis was unfinished; the defensible next step is fixed-evidence **direct vs atomic** on a claim/evidence benchmark. |
| Handout | Empirical comparison vs baselines/ablations; clear narrative; do not claim more than you measured. |

A finishable course scope is: **one controlled SciFact (or SciCiteVal) comparison of direct vs atomic on Claude Sonnet 5.5**, plus the working authoring app. CiteWorth, CitationR, CiteError, PDF GROBID, and dense retrieval are stretch — not blockers for a credible report.

## What Ben's five agents do

1. **Reference List Extractor** — LLM reads a PDF bibliography into JSON.
2. **In-Text Statement Extractor** — per-reference LLM pass to find citing sentences.
3. **Citation Verification** — web-search the source; label SUPPORTED / PARTIALLY_SUPPORTED / NOT_SUPPORTED / SOURCE_UNAVAILABLE; invent a rewrite.
4. **Missing Citation Auditor** — orphaned markers + uncited bibliography entries (schema says "three areas" but only two are specified).
5. **Synthesis** — LLM merges everything into a prose report.

## What is wrong or mismatched

1. **Architecture clash.** CitationCop already has deterministic parse (`NumericParser`), BM25 retrieval, quote-validated verification, and Suggest analysis. Replacing that with five PDF chats means the app, tests, and `evaluation.run` no longer share one verifier — the opposite of the team roadmap.
2. **Wrong labels for SciFact / the app.** Ben collapses contradiction and absence into `NOT_SUPPORTED`. The proposal and code need **contradicted** vs **insufficient** separated. `SOURCE_UNAVAILABLE` is our `not_assessed`, which must not be scored as a semantic error.
3. **Weak partial-support definition.** "Touches on the topic but exaggerates" rewards topical similarity. The research claim is about **mixed atomic support** (accuracy yes, latency no).
4. **Web search is out of scope for the graded comparison.** SciFact evaluation freezes the abstract as evidence. Live web search is non-reproducible, can invent or fetch the wrong paper, and costs money. Discovery stays optional Crossref/OpenAlex + local library, with an evidence gate.
5. **LLM parsing burns budget for little gain.** Agents 1–2 re-do what parse already does for numeric manuscripts. Blueprint priority: structured text first; PDF parsing is stretch.
6. **No decomposition ablation.** Agent 3 is a single whole-sentence judge. That cannot answer RQ1 (atomic vs strong direct).
7. **Repair mixed into verification.** Suggested rewrites belong in Suggest/repair, then **re-verified**. Ben's Agent 3 writes repairs in the same call without a second evidence gate.
8. **Agent 4 is incomplete for "missing citations".** Orphaned markers / uncited bib entries are inventory issues (Parse). The product service "missing citations" is **uncited claim → candidate → evidence gate** (already CIT001/CIT008).
9. **Agent 5 is free if deterministic.** `SuggestAgent.analyze()` already builds the author-facing summary with no model call.

## What is right in Ben's draft (keep the idea)

- Fresh context per hard judgment (we already isolate claim+evidence payloads).
- Strict JSON-only outputs.
- Explicit unavailable-source state.
- Conservative rewrite language for unsupported claims.
- Human-facing summary of counts and priority repairs.
- Preference for Claude Sonnet 5.5 as the primary live model for the experiment.

## Agent chaining we will keep

```
ParseAgent  →  citation inventory, sentences, source mapping   (no LLM)
CheckAgent  →  worthiness + decompose/verify via one Engine     (LLM only here)
SuggestAgent → issues, repairs, analysis, recommendations      (LLM only for rewrite / candidate verify)
```

All semantic judgments go through `make_engine()` so the UI and SciFact runner use the same prompts.

## Prompt changes decided (schemas unchanged)

Schemas stay `atoms`, `label/reason/quotes/limitations`, `needed/reason`, `replacement/rationale` so validators and tests do not break.

| File | Change |
| --- | --- |
| `verify.txt` | Sharpen contradicted vs insufficient; ban topical similarity; require entity/number/scope match; keep quote rule. |
| `direct.txt` | Make the baseline explicitly strong (clause-by-clause internal check, must catch conjunction overclaims). |
| `decompose.txt` | Stronger anti-over-split / anti-dropped-qualifier rules; keep fallback-friendly wording. |
| `worthiness.txt` | Clearer yes/no examples for missing vs unnecessary citations (same prompt serves both screens). |
| `repair.txt` | Stronger "only supported assertions", no new citations/titles, empty if nothing supported. |

## Budget posture before any large run

- No full SciFact test until: prompts frozen, 5-example Claude pilot inspected, cost projected with 25% buffer.
- Primary model: `claude-sonnet-5-5` (`--provider anthropic`). Gemini remains backup; OpenAI is blocked on 429 until billing clears.
- Skip `direct_review` on the first full pass if cost is tight; it is a secondary comparator.
- Parse / inventory / analysis stay free (no LLM).

## Amendments to experiment plan

See `docs/experiment_plan.md` — primary model locked to Claude Sonnet 5.5; Ben's chat agents explicitly non-adopted.
