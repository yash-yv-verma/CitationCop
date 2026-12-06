# 1. The team agreement

CitationCop is already an integrated application. The purpose of this roadmap is to help Person 1 and Person 2 turn its replaceable baseline components into defensible research components without breaking the user workflow. Person 3 owns the integration, application, candidate-search workflow, author review, persistence and exports. No teammate is being asked merely to fill an empty stub before the application can start.

Keep the product's functionality, but keep the research question focused: does atomic claim decomposition improve citation-support verification over a strong direct LLM judge when the model, evidence and evaluation protocol are controlled? Missing-citation recommendations, local citation placement, metadata checking and repair remain application features. They do not each require another dataset and paper-sized research contribution.

## Agree before changing code

| Decision | Recommended starting position | Owner |
| --- | --- | --- |
| Research endpoint | Fixed claim/evidence support classification; one primary benchmark and a small human-checked partial-support slice. | Person 1, reviewed by all |
| Model | One accessible model for the primary comparison; same model/version for all methods. | Person 1 |
| Evidence | Freeze identical passages/abstracts across direct, atomic and review baselines. | Persons 1 and 2 |
| Product support | Numeric citations, text-extractable manuscripts, accessible evidence, local single-user app. | Person 2 with Person 3 |
| Primary metrics | Macro-F1 and false acceptance of non-supported claims, plus coverage/cost as diagnostics. | Person 1 |
| Budget | Small approved pilot, measured forecast, provider hard limit and explicit approval for scale-up. | All |
| AI assistance | Confirm course policy and document supplied code versus the team's work. | All |

The professor's feedback is addressed by narrowing the scientific claim, not by pretending the auxiliary features cost no engineering. Use the provided implementations for those features until the main comparison works. Do not add a new model-training project, an unrestricted literature crawler or a production multi-user deployment.

## Responsibility boundaries

Person 1 must deliver a reproducible model comparison and defensible error analysis, not just a prompt. Person 2 must deliver trustworthy text/source identity and evidence provenance, not just a folder of PDFs. Person 3 must preserve the end-to-end workflow and make the evidence, limitations and edits understandable to an author, not just display an aggregate score.

A component is ready to merge only when it has code, tests, a small real example, a documented interface and a clear known-limit statement. A notebook screenshot without reproducible inputs/outputs is not an integration deliverable.

# 2. What is shipped and what remains your work

## Working implementation supplied

The package contains parsing, source mapping, BM25 retrieval, deterministic and live LLM engines, citation-worthiness screening, local placement/swap checking, source discovery adapters, evidence-gated recommendations, accepted-edit handling, export, usage logging, caching, the UI and experiment scripts. Seventy-eight software/API tests passed at release. The live API adapters are mocked in those tests; real model accuracy and live provider access are not established by the release.

| Area | Already executable | Team work still required |
| --- | --- | --- |
| Verification | Typed atomic/direct/direct-review pathways, strict JSON checks, exact quote validation, aggregation. | Choose/configure a model, improve prompts on development data, run genuine controlled comparisons. |
| Data | JSONL schema, SciFact adapter, paper/lineage-connected split tool, freeze/metrics utilities. | Obtain licensed data, inspect the adapter, annotate the partial-support slice, audit splits and provenance. |
| Parsing | Numeric text/PDF/DOCX/basic LaTeX extraction and citation/reference offsets. | Validate on the team's real paper formats; fix demonstrated failures rather than promising every format. |
| Retrieval | Offset-preserving BM25 passages and local source ranking. | Measure retrieval coverage and optionally add one controlled improvement behind the same contract. |
| Source identity | DOI normalization, mapping and optional canonical metadata import. | Check version/identity mistakes and define manual review rules for ambiguous matches. |
| Application | Full author workflow and exports. | Integration review, real-provider pilot, demo on accessible real evidence and presentation polish. |

## Read these files first

All teammates: README.md, citationcop/models.py, components.py, ports.py, and tests/test_api.py. Then run the offline demonstration and accept/re-audit its repairs. Understanding what reaches the UI is more useful than immediately changing prompts.

Person 1: services/verification.py, services/llm.py, prompts/, services/pipeline.py, evaluation/common.py, run.py and metrics.py.

Person 2: services/parsing.py, services/retrieval.py, services/scholarly.py, evaluation/prepare_scifact.py, split.py and parser/retrieval tests.

Person 3: app.py, static/app.js, storage.py, services/repairs.py, services/exports.py and scripts/browser_smoke.py.

## Do not relabel evidence

Offline demo outputs are software evidence only. Annotated development examples are not independent test results. A model's own judgment is not automatically a gold label. Exact quotes prove provenance, not entailment. A scholarly record proves neither that a paper's conclusion is true nor that it supports this claim. These distinctions must survive the UI, dataset, paper and poster.

# 3. Exact integration map

The only normal replacement entry points are the factories in citationcop/components.py. Keep routes, JSON names and UI behavior stable. The pipeline calls these factories; the evaluation runner calls the same engine factory. This prevents an impressive notebook model from being disconnected from the application.

| Factory / contract | Person | Inputs -> outputs | Downstream consumers |
| --- | --- | --- | --- |
| make_engine() / Engine | 1 | AuditOptions, Settings, Store, run_id -> object implementing decomposition, verification, worthiness, repair_text, VERSION. | pipeline.audit_project, recommend, propose_rewrite; evaluation.run. |
| make_parser() / Parser | 2 | canonical/raw text, title, format -> ParsedDocument. | Project ingestion/update, reviewed-copy creation. |
| make_retriever() / Retriever | 2 | query, Source list, k -> Evidence list; rank_sources -> ranked source dictionaries. | Audit evidence, local source discovery, recommendation. |
| Source and Evidence identity | 2, reviewed by 3 | Source bytes/metadata -> normalized source record and stable offsets. | Quotes, metadata checks, repairs, exports. |
| API/UI/persistence | 3 | Typed component outputs -> reviewable project/audit/repair workflow. | Author and downloadable artifacts. |

## Integration signatures

```python
# Person 1's engine object
VERSION: str

def decompose(text: str, context: str = "",
              max_atoms: int = 8) -> list[str]: ...

def verify(claim: str, evidence: list[Evidence],
           direct: bool = False,
           review: bool = False) -> Verdict: ...

def citation_needed(text: str,
                    section: str) -> tuple[bool, str]: ...

def repair_text(claim: str,
                verdicts: list[Verdict]) -> str: ...
```

The ellipses above describe a contract, not missing implementations: HeuristicEngine and LLMEngine already implement it. Preserve the offline engine while improving the live path. Keep transport/billing/caching in JSONClient instead of inserting ad hoc model calls into a prompt notebook or UI button.

Person 2's parser exposes parse(text, title='', format='text'). The retriever exposes retrieve(query, sources, k=5) and rank_sources(query, sources, k=5), plus VERSION. All coordinate-bearing output uses the exact stored canonical/source text. A parser that normalizes whitespace must return the normalized document text together with offsets into that same text.

## Controlled changes only

Do not rename supported/partial/contradicted/insufficient/not_assessed/error without a shared migration. Do not replace source IDs with titles. Do not return probability-like values as evidence scores unless a separate calibrated definition exists. P1/P2 can add new modules and change the factory; Person 3 should not have to rewrite the UI for an algorithm replacement.

# 4. Shared contracts and golden examples

## Data invariants to test before a pull request

For every parsed sentence, document.text[s.start:s.end] equals s.text. For every evidence passage, source.text[e.start:e.end] equals e.text. For every accepted quote, the quote is a contiguous substring of an allowed evidence passage and its source-relative offsets are correct. IDs must remain stable within the persisted run. These are executable assertions, not documentation aspirations.

Every Source must state its scope: full_text, abstract, excerpt or metadata_only. Metadata-only records cannot supply verdict evidence. Source.origin records provenance, while metadata_verified describes canonical metadata resolution; it must not be set by an untrusted browser request simply because a title sounds plausible.

## Verification outcome convention

| Situation | Expected classification behavior |
| --- | --- |
| Every assertion is supported | supported, with exact source quotations and limitations. |
| At least one assertion is supported and another is not established or is contradicted | partial at aggregate level; preserve the contrasting atom labels in the detail. |
| Evidence directly conflicts and no supported subset changes the aggregate | contradicted. |
| Accessible evidence does not establish support or contradiction | insufficient. |
| Source text absent or assessment not performed | not_assessed, not insufficient/contradicted. |
| Provider/schema/processing failure | error; a supported atom must not conceal the failure as a partial success. |

The supplied aggregate() implements this convention, including conservative precedence for error and not_assessed. Any proposed change must be preregistered, tested and applied equally to all methods. Do not change the mapping after looking at held-out results.

## Golden integration fixture

Use the included synthetic demo as a plumbing fixture. In addition, build a small real-evidence fixture with independently reviewed labels. Include: fully supported, partially supported, contradiction, unrelated evidence, metadata-only, absent reference, uncited own-result sentence, uncited prior-work assertion, same-paragraph citation swap, failed model response, overlapping edit, and re-audit of an accepted citation addition.

For each fixture store the raw permitted source, canonical text, source identity/version, sentence/quote offsets, expected issue class and expected repair eligibility. Never write expected outputs by copying the model's result. P1 owns semantic annotations, P2 owns extraction/identity, and P3 owns the UI/export acceptance record.

## Example checks

```python
assert doc.text[s.start:s.end] == s.text
assert source.text[e.start:e.end] == e.text
assert source.text[q.start:q.end] == q.text
assert q.source_id == e.source_id
assert verdict.label in ALLOWED_LABELS
```

A valid quote can still be irrelevant, negated or about another population. Human annotation must evaluate meaning after these mechanical tests pass. Use at least two teammates for an initial shared annotation round, record disagreements and resolve the rubric before scaling.

# 5. Person 1 - define labels and prepare the study

## P1-A: lock a narrow experiment

Write docs/experiment_plan.md before spending on large runs. State the hypothesis, dataset adaptation, label set, model/version, evidence policy, methods, primary metrics, source/lineage split, test-opening rule, cost cap and planned ablations. Explicitly state that a negative result is acceptable. The goal is a defensible comparison, not engineering a win for decomposition.

Choose one primary dataset. The supplied SciFact adapter offers an accessible starting format for scientific claim/abstract verification, but its domain and unit of evaluation differ from full-manuscript citation auditing. It does not supply a partial-support class. [R1] Either keep the primary three-label benchmark and add a small same-source partial-support analysis, or choose a verified citation-support dataset with suitable labels. Confirm availability and terms before committing.

## P1-B: annotation rubric

Create docs/annotation_rubric.md with definitions, positive/negative examples, source scope and decision rules. Annotators must check entity, numerical value/unit, direction, population/dataset, comparator, conditions, modality and causal wording. A source's topic is not support. Absence from an abstract is insufficient evidence, not proof that the full paper contradicts the claim.

For a partial-support example, identify each assertion and which exact passage supports it. Unsupported added clauses should be clearly outside the supplied evidence. Do not annotate a clinically or scientifically plausible clause as supported from general knowledge; the task is evidence-relative.

## P1-C: starter data and human review

Start with 30-50 development pairs for inspection. This is a planning target, not a benchmark-size requirement or a performance guarantee. Have two teammates label the same initial subset without model predictions. Record agreement, disagreement reasons and adjudicated labels. Revise the rubric on development material only.

For a controlled overclaim slice, add one unsupported clause or change one qualifier to an existing supported example. Preserve the original example ID in lineage_id, retain source paper IDs, store the exact transformation and have a human verify the new label. Keep variants of one source/claim together across splits. Do not use a generator's intended label as final ground truth.

## P1-A/B/C deliverables

A versioned experiment plan, annotation guide, inspected JSONL sample, disagreement log, dataset/license note and evidence of a clean split. Exit criteria: every evaluation field has a definition; no annotation depends on model output; partial-support cases genuinely mix supported and unestablished assertions; all source identities and text spans are traceable. Person 2 reviews provenance and split connectivity before the first locked test run.

# 6. Person 1 - improve the engine without weakening the baseline

## P1-D: make the direct judge genuinely strong

Read prompts/direct.txt and verify.txt. The direct baseline must receive the complete original claim, the same evidence as atomic mode, and explicit instructions to inspect every clause, number, qualification, comparison and scope restriction. It must be allowed to return partial support and quote evidence. Do not compare decomposition with a deliberately vague yes/no prompt.

Use the same model endpoint/version and output schema. Match evidence budgets and report actual token/call cost. Different methods naturally use different numbers of requests; the direct_review method gives a useful additional-compute comparator but is not automatically token-matched to atomic mode. Explain the remaining compute difference in the report.

## P1-E: improve decomposition on development examples

Modify prompts/decompose.txt and, only when necessary, LLMEngine.decompose in services/verification.py. Atoms must preserve entities, numbers/units, negation, causal modality, comparison target, quantifiers and the experimental conditions attached to the original sentence. Do not convert 'may improve on dataset X' into 'improves generally.' Avoid splitting noun lists into unsupported propositions.

The supplied guards check some numeric, negation and lexical-coverage properties and fall back to the original claim when those checks fail. They are not a semantic-equivalence proof. Add development tests for dropped qualifiers, anaphora, coordinated clauses, attribution and overly many atoms. Returning the intact claim is safer than silently losing an assertion.

## P1-F: keep evidence checks and failures explicit

VerifyOutput restricts the model to supported/partial/contradicted/insufficient plus exact quotes. validate_quotes accepts only evidence IDs supplied in the request and contiguous text. An evidence-dependent verdict without a valid quote is downgraded. Preserve that check. Never replace rejected evidence with an invented paraphrase formatted as a quote.

A provider timeout or invalid JSON is an error, not a supported/unsupported judgment. Source absence is not_assessed. Run-level failures must appear in coverage and analysis. Keep bounded request sizes, usage recording and the no-hidden-retry behavior of JSONClient.

## Repair and citation-worthiness responsibility

Citation-needed screening and rewrite generation share the engine but are auxiliary application features. Improve obvious development failures, especially own-methods/results versus externally sourced statements, without creating another benchmark campaign. A rewrite must be checked against evidence again and remain pending for author review. This feature must not become unrestricted paper rewriting.

## Deliverables and merge gate

Submit the prompt changes, engine/version update, targeted tests, a 10-example development error comparison and token/cost traces. Preserve make_engine() and the Engine interface. Run the full suite and the UI demo with Person 3. Do not merge a prompt that changes the response schema without updating validators and all consumers.

# 7. Person 1 - run the controlled evaluation

All commands below run from the repository root in the activated virtual environment. Obtain permitted labelled dataset files yourself; the ZIP does not redistribute a benchmark or include hidden labels. Inspect each data adapter before trusting its output.

## Prepare a fixed-evidence dataset

```bash
python -m evaluation.prepare_scifact \
  --claims data_raw/claims_train.jsonl \
  --corpus data_raw/corpus.jsonl \
  --output data_eval/pairs.jsonl \
  --confirm-labelled

python -m evaluation.split \
  --input data_eval/pairs.jsonl \
  --output-dir data_eval/split --seed 42
```

The adapter creates claim/abstract pairs and preserves source/claim lineage. It does not reproduce the official document-retrieval task or official split. Report this adaptation explicitly. The split joins examples sharing any source paper or lineage, then assigns connected groups. Large connected groups may cause imbalanced counts; inspect the manifest rather than promising an exact 60/20/20 example ratio.

## Pilot on development data

Configure the live provider first. Start with five examples, inspect predictions and actual provider usage, and approve a larger run only after the cost estimate is credible.

```bash
python -m evaluation.run \
  --data data_eval/split/dev.jsonl \
  --output runs/dev_direct_001.jsonl \
  --engine live --method direct \
  --limit 5 --max-calls 30 --consent-live
```

Run corresponding atomic and direct_review pilots with distinct output filenames. The runner refuses to overwrite an existing prediction file. Default limit is five; --limit 0 means all rows and must only be used after the pilot. max-calls is a total cap for that evaluation run, not a cap per example, and the configured global cap may be lower.

## Freeze before test

Finalize prompts, model/configuration, annotation decisions, thresholds and planned analyses on development data. Save the dataset/split checksums and provider settings separately without secrets. The supplied freeze tool hashes prompts, service code, contracts/factories and evaluation code, but it is not a complete experimental preregistration by itself.

```bash
python -m evaluation.freeze \
  --output runs/frozen_v1.json

python -m evaluation.run \
  --data data_eval/split/test.jsonl \
  --output runs/test_direct_v1.jsonl \
  --engine live --method direct --limit 0 \
  --max-calls 300 --consent-live \
  --allow-test --frozen-config runs/frozen_v1.json
```

Use the same frozen manifest for atomic and direct_review. The CLI's AuditOptions cap is 300 calls per run, and Settings can impose a lower cap. For larger studies, define deterministic, recorded shards before opening test results, run each once with appropriate approved limits, and merge unique IDs without dropping failures. Do not raise limits impulsively during an expensive run.

# 8. Person 1 - analyze, report and avoid misleading results

## Primary measures

Macro-F1 averages per-label F1 over a preregistered label set. False acceptance is the fraction of gold non-supported examples predicted supported. Report coverage separately so abstaining on everything cannot masquerade as a successful verifier. Include errors/not_assessed in the denominator and explain how they affect the primary endpoint.

The supplied metrics script gives absent classes F1=0. For the three-label SciFact adaptation, explicitly pass supported,contradicted,insufficient. For a four-label overclaim slice include partial and report it separately; do not compare incompatible macro averages as though they measure the same task.

```bash
python -m evaluation.metrics \
  --predictions runs/test_direct_v1.jsonl \
  --compare runs/test_atomic_v1.jsonl \
  --labels supported,contradicted,insufficient \
  --bootstrap 2000 --seed 42 \
  --output runs/comparison_v1.json
```

The paired difference is atomic minus direct in this command because --compare is the alternative and --predictions is primary. Bootstrap resamples connected source/lineage groups, not individual dependent variants. Matching example IDs, gold labels and group IDs are required. Few independent groups produce unstable intervals; report the warning and do not equate a wide interval with proof of equality.

## Planned ablations

Use a small set that answers the main question. Direct versus atomic tests the decomposition intervention. Direct_review helps inspect extra-inference effects. An intact-claim fallback rate measures how often decomposition guards reject outputs. On a manually annotated subset, compare correct and incorrect decomposition rather than presenting only the final label.

A retrieval ablation is secondary and should be separate from the fixed-evidence primary comparison. Changing both retrieval and decomposition at once prevents a clean attribution. Do not remove quote provenance checks in the user-facing app merely to obtain a stronger-looking score; any offline ablation must remain explicitly labelled.

## Error analysis template

For each reviewed failure, store example ID, source group, gold/predicted label, method, exact source passage, decomposition, quote validity, failure category and adjudication note. Useful categories are missed unsupported clause, dropped qualifier, causal/scope inflation, wrong entity/comparator, numerical/unit error, contradiction versus absence confusion, retrieval miss, inaccessible evidence and provider/schema error.

Have a second teammate inspect a blinded sample of disagreements. Judge correctness without seeing which method produced the answer when feasible. Report the sampling procedure. Avoid using the same LLM that generated predictions as the only judge of which method won.

## What Person 1 hands over

Final predictions, frozen manifest, data/split hashes, metrics with intervals, cost/latency summaries, a short error table, limitations and reproducible commands. No claim of novel atomic decomposition itself: atomic factual decomposition and citation-support evaluation have substantial prior work. [R2-R3] The contribution is this focused comparison and integrated, conservative application, not the first ever citation checker.

# 9. Person 2 - trustworthy manuscript ingestion

## P2-A: inspect extraction before adding a new parser

Run a small permitted set of manuscripts resembling the intended demo, ideally 5-10 with numeric citations and text-based PDFs. This is an engineering target, not a formal benchmark. Compare canonical text with the original: reading order, section labels, line-wrap artifacts, sentence boundaries, citation ranges, reference numbering and bibliography boundary.

Record failures in docs/parser_cases.md with a minimal reproducible input and expected structure. Prioritize failures that cause wrong claims or references. A clean-looking UI cannot compensate for two-column text read in the wrong order or a citation attached to the next sentence.

## Files and integration seam

Change extract_file and NumericParser in services/parsing.py or add a new implementation and switch make_parser() in components.py. Preserve ParsedDocument and its canonical coordinate system. Keep the file-type/size checks at the API boundary. Do not introduce shell execution of arbitrary uploaded documents or fetch arbitrary URLs supplied inside papers.

The parser receives text after file extraction. If a new parser needs raw PDF structure, propose an explicit ingestion adapter with Person 3 rather than hiding bytes inside a string field. Preserve the current text-paste path as a reliable fallback. Add warnings for unsupported modes instead of silently converting empty output into a valid paper.

## P2-B: reference identity and citation scope

Validate [1], [1,3-5], repeated markers, missing bibliography entries, duplicate entries and citations placed near punctuation. Source mapping is explicit: a Source.ref_ids list connects a stored source to manuscript markers. Do not infer identity solely from embedding similarity between a title and a claim.

Check paragraph IDs because local citation-placement detection uses same-paragraph alternatives. Moving a paragraph boundary can change which swaps are considered. Preserve sentence IDs within a run and supply the correct offsets for every sentence/reference. Multi-sentence citation scope, author-year conventions and footnote citations need separate rules/tests before being advertised.

## Acceptance criteria

Every extracted sentence/reference slice matches document.text. An unsupported scanned file is rejected or explicitly routed to a separately reviewed text input. The bibliography is not treated as claim sentences. A dangling marker is detected. At least one genuine manuscript is reviewed end-to-end by someone other than the parser author. Tests include a simple PDF and DOCX generated locally, numeric ranges, basic LaTeX and a deliberately unsupported image PDF.

## What not to do

Do not spend the entire project deploying a complex scientific-PDF stack before producing a real verification experiment. Do not add OCR as an untested default. Do not promise every venue/style. Do not silently remove text, change reported quantities or replace problematic source content with an LLM summary. Parser improvements must make the evidence more faithful, not merely the UI cleaner.

# 10. Person 2 - source resolution and retrieval

## P2-C: keep source identity separate from support

Inspect services/scholarly.py and Source fields. Crossref/OpenAlex discovery is wired by Person 3, but Person 2 owns correctness of normalization and evidence association. A DOI identifies a record; it does not prove that the local uploaded file is the same version or that its findings support the manuscript. Title/author/year checks should flag ambiguity, not auto-merge unrelated sources.

The app accepts canonical candidate imports through server-held IDs. Keep metadata_verified protected from arbitrary client input. Preserve origin and evidence scope. If a source has only metadata, report metadata_only and require evidence text for verification. When comparing a preprint with a journal version, preserve the version distinction; a year/title difference may not be an error.

## P2-D: establish the BM25 baseline

Read services/retrieval.py. retrieve(query, sources, k) returns Evidence records with source ID, text, start/end, optional page, scope and a ranking score. rank_sources supports the local search UI and recommendation selection. Retain both methods if replacing the implementation. The app presents scores as retrieval values, never support probabilities.

Start by checking whether the annotated supporting/contradicting sentence appears among the top passages. For a small development subset, record evidence Recall@k, chunk length, overlap, duplicate passages and failed matches. Inspect qualitative failures before choosing a new model. Metadata/title matches must not be passed to the verifier as if they were paper text.

## Optional improvement, only after the baseline works

Try one controlled change: better sentence-window chunks, section-aware ranking, or a dense/hybrid retriever. Add it in a separate module and switch make_retriever() through a controlled configuration/factory change. Pin the embedding model/version, record text normalization and keep original source offsets. Do not replace evidence text with normalized or embedded text that cannot be traced back to the original stored source.

Do not change retrieval for the fixed-evidence verification experiment. The evaluation runner deliberately receives the same passages for all methods. Retrieval results can be reported as a secondary engineering diagnostic or later ablation, not mixed into the primary causal claim about decomposition.

## P2-C/D deliverables

A source identity checklist, a small metadata mismatch test suite, development retrieval diagnostics, one optional improvement with baseline comparison, and passing offset tests. Crossref/OpenAlex current access/pricing should be confirmed on the team's own account. [R4-R5] A failed network lookup must leave a source unresolved; it must not trigger LLM invention of a title, author, DOI or abstract.

# 11. Person 2 - dataset integrity and reproducibility

## P2-E: a provenance manifest

For every data source, record dataset/paper URL or identifier, version/download date, license/terms, original file checksum, preprocessing script, field mapping, exclusion rules and evidence scope. Store data only where the team is authorized to keep it. Do not commit private manuscripts or third-party datasets merely because the repository is convenient.

The evaluation Example schema is in evaluation/common.py. Required fields are id, source_paper_ids, claim, label, evidence and provenance. Optional lineage_id groups variants from the same original claim; group_id and split are assigned/validated during preparation. Source IDs must denote original papers consistently, not file fragments or newly randomized IDs for every row.

```json
{
  "id": "example_001",
  "lineage_id": "original_claim_01",
  "source_paper_ids": ["paper_42"],
  "claim": "A bounded, externally checkable claim.",
  "label": "insufficient",
  "evidence": [{
    "source_id": "paper_42",
    "text": "Exact permitted evidence text.",
    "scope": "abstract"
  }],
  "split": "dev",
  "provenance": "Dataset/version + processing note"
}
```

This is a format example, not a scientific annotation. Keep real gold labels separate from model judgments. Validate duplicate IDs, empty passages, malformed labels and unknown source identities before running a model.

## P2-F: connected splits and lineage

Examples sharing any source paper must stay in the same split. Multi-source examples connect those papers. Variants or claim/abstract pairs with a common lineage_id also stay together, even when their source lists differ. The split tool implements both connections. Inspect the resulting number of independent groups and class distribution; do not split a connected component just to achieve attractive proportions.

For transformations, set lineage_id to the unmodified parent claim and preserve original source IDs. Avoid near-duplicate templates across train/test where possible. If the selected benchmark has an official split, explain whether you use it, how it satisfies source separation, or why your adapted split differs. Never present adapted fixed-evidence scores as the official leaderboard task.

## Pre-test signoff

Person 2 signs off source/lineage disjointness, fixed evidence, checksums and exclusions. Person 1 signs off labels, prompt/config freeze and analysis choices. Person 3 verifies that the same engine/version used by evaluation is accessible through the app. After signoff, test errors are analyzed as results, not used to secretly retune prompts. A genuine bug fix requires an explicit amendment and a transparent rerun policy.

# 12. Pull requests and integration procedure

## Branches and ownership

Use feature branches such as p1/qualifier-preserving-decomposition and p2/reference-boundaries. Avoid two people editing models.py simultaneously without a contract discussion. Keep changes small enough to review: one parser fix, one prompt revision, one retrieval experiment. Person 3 reviews changes touching API output, stored schema, export assumptions or component factories.

## Required pull-request record

Each pull request states the problem, changed files, preserved/changed contract, development examples, tests run, cost of any paid calls, expected limitations and rollback procedure. Include a before/after example with real permitted evidence or a clearly marked synthetic fixture. Do not put API keys, confidential prompts or hidden test outputs in the pull request.

## Merge sequence

First run unit and contract tests for the changed module. Next run the whole pytest suite. Then instantiate the new implementation through components.py and run the offline golden workflow. Finally run a small live pilot only when the change affects model transport/prompts and budget approval exists. Person 3 checks that claim details, quotes, recommendations, accepted repairs and exports still use the new component's output correctly.

```bash
python -m pytest tests/test_verification.py -q
python -m pytest tests/test_parsing.py -q
python -m pytest tests/test_pipeline_repairs.py -q
python -m pytest -q
python scripts/browser_smoke.py
```

The browser command requires Playwright and a usable Chromium installation. Use python -m playwright install chromium once where downloads are permitted. Mocked transport tests should remain deterministic and free; do not put paid LLM calls into normal CI.

## Versioning and rollback

Update the component VERSION string when behavior changes. Retain the previous baseline implementation or commit so an experiment can be reproduced. Recreate the frozen manifest only through a documented new experimental version before a new test evaluation, not to bypass a mismatch warning after tuning on results.

No database schema migration framework is included. Avoid breaking persisted records. A schema change needs a versioned migration or a clearly documented fresh-data development workflow. Do not delete a user's project silently to make tests pass. Back up local data before migration experiments.

## Integration meeting agenda

Demonstrate one component output reaching the UI; review one error case and one unavailable-source case; inspect the test diff; reconcile costs; assign the next smallest measurable task. The meeting should end with an executable artifact and a decision record, not only a discussion of future improvements.

# 13. Joint acceptance tests and failure drills

The existing release tests provide a starting floor, not a substitute for testing your replacements. P1 and P2 must add targeted cases; P3 runs the integrated acceptance suite after each meaningful merge.

| Scenario | Expected behavior | Primary owner |
| --- | --- | --- |
| Source supports only one of two assertions | Detail exposes both atoms; unsupported portion is not silently blessed. | P1 |
| Decomposition drops a population/number/negation | Guard/fallback or explicit failure; preserve original claim meaning. | P1 |
| Model fabricates a quote or evidence ID | Reject quote; no supported repair from invalid evidence. | P1 |
| Provider timeout/invalid JSON | Error/partial-run warning, cost uncertainty logged, no automatic success fallback. | P1 + P3 |
| Missing source/full text | not_assessed with upload/mapping action, not a misconduct or false-claim judgment. | P2 + P3 |
| Numeric citation range and absent bibliography entry | Correct mapping/range expansion and explicit dangling-marker issue. | P2 |
| Wrong source attached to a DOI marker | Identity mismatch flagged; no blind bibliography replacement. | P2 |
| Two genuinely swapped citations | Both alternative directions verified; one human-reviewed two-patch repair. | P1 + P2 |
| Candidate only shares topic | No citation addition unless evidence gate passes. | P1 + P3 |
| Accepted edits overlap | Acceptance blocked; existing manuscript remains intact. | P3 |
| Source changes after audit | Old snapshot retained and stale-source warning; new audit uses new evidence. | P2 + P3 |
| Reviewed copy adds a reference | New marker/bibliography retained and mappings valid on re-audit. | P3 |
| Source/lineage appears in two splits | Validation fails before experiments. | P2 |

## Failure drills before the presentation

Disable the network and show that a cached/offline demonstration still opens without pretending to be live research. Set a low call budget and confirm an interrupted run reports incomplete coverage. Remove a mapped source and confirm its claim is not assessed. Submit a deliberately invalid quote through a mocked provider and confirm the evidence gate rejects it.

Then accept one edit, reject another, and verify the exported manuscript contains only the accepted change. Open the PDF and DOCX exports. Create a reviewed copy and re-audit it. Check that the prior project remains available and that synthetic metadata never becomes a real publication in the bibliography.

## Acceptance artifact

Save an integration-test record containing commit hash, component versions, test output, a screenshot of the workflow, one export bundle and the known-limit list. Use public or invented permitted examples for the repository artifact; keep private source texts out of shared logs. This record lets the professor distinguish an integrated application from disconnected notebooks.

# 14. Execution gates, budget and scope control

Use gates rather than stale calendar dates. The ordering matters more than a fixed number of days, and no gate requires all stretch features. Assign a named owner and reviewer to each row in the team's issue tracker.

| Gate | Person 1 | Person 2 | Person 3 / exit evidence |
| --- | --- | --- | --- |
| G0: shared launch | Understand labels and engine paths. | Inspect canonical offsets/mapping. | Everyone runs demo, reviews repairs and exports. |
| G1: real pilot | Annotate a small set; strong direct baseline. | Verified sources/extraction; initial split. | Five-example live trace and cost reconciliation. |
| G2: development | Improve decomposition on dev; freeze study design. | Retrieval/identity diagnostics; lineage audit. | New components integrated through factories; tests pass. |
| G3: locked experiment | Run direct/atomic/review; no test tuning. | Freeze checksums and exclusions. | Preserve results, versions, costs and app compatibility. |
| G4: analysis | Metrics, intervals, errors, limitations. | Blind review of source/retrieval failures. | Full real-evidence workflow and resilient demo. |
| G5: submission | Scientific narrative and honest conclusions. | Data/provenance appendix. | Report, poster, reproducibility pack and disclosure. |

## Practical early tasks

First session: all three run the demo and read the contracts. Person 1 creates the experiment plan/rubric, Person 2 selects and checks source files, and Person 3 creates the repository/issue structure. Next session: inspect the same 10-20 real claim/evidence examples together and identify label/parsing disagreements. Then run the smallest approved live pilot. This gives the team evidence before it commits to broad improvements.

## Spending approvals

Use one shared ledger with run ID, owner, purpose, dataset split, example count, model/version, forecast, measured usage and provider bill. A person should not independently launch a full test and discover afterward that a teammate already ran it. Cache reuse, failed-call uncertainty and extra review passes must be reported.

A suggested planning cap is $5 for pilots, $25 for the main comparison, $20 for ablations and $10 contingency, subject to observed prices and team approval. This is an example budget, not a forecast. Hardware, hosting and scholarly access charges are separate where applicable. The application can run its offline workflow for no API charge; live verification quality still needs evaluation. The course template recommends small pilots and spending limits. [R6]

## Cut complexity, not useful workflow

When time or money is tight, retain one model, fixed evidence, numeric citations, a bounded source collection and the existing UI. Drop a second model, dense-retrieval experiment, broad citation-style support or extra benchmark first. Do not cut the strong baseline, leakage checks, evidence provenance, author review or failure reporting. Do not claim auxiliary features are validated merely because their screens work.

# 15. Final handoff, reporting and resources

## Person 1 completion package

Provide the final engine/prompt version, annotation rubric, experiment plan, benchmark adaptation note, raw prediction files, data/split hashes, frozen manifest, cost/latency summary, macro-F1 and false-acceptance intervals, paired differences and an inspected error sample. Explain whether decomposition helped, hurt or was inconclusive. Keep the test set out of subsequent prompt development unless a new evaluation plan is explicitly declared.

## Person 2 completion package

Provide extraction/reference fixtures, offset invariants, source-identity/version review notes, provenance/license manifest, split connectivity report, retrieval diagnostics and the parser/retriever replacement commits. Include unresolved layout/citation-style failures and a reliable manual-input fallback. Evidence must remain inspectable after import, audit, recommendation and export.

## Person 3 completion package

Integrate reviewed branches, preserve the offline demo, run the full tests, exercise a real-provider pilot, capture a permitted end-to-end example, verify exported PDF/DOCX/BibTeX and keep installation instructions current. Report live service limitations separately from software tests. Never present supplied implementation as an independently authored team contribution where course rules require disclosure.

## Report/poster narrative

Problem: citation relevance is not the same as full claim support. Method: compare direct and atomic verification using the same evidence/model, then integrate the result into a conservative author workflow. Experiment: source/lineage-disjoint data, untouched test set, appropriate labels, grouped intervals and cost accounting. Results: actual measured numbers only, including negative results. Limitations: benchmark/domain mismatch, decomposition/retrieval errors, incomplete access, model bias and unvalidated auxiliary features.

The app demonstration and the experiment complement each other. A strong product story does not excuse weak evaluation, and a negative decomposition result does not invalidate a useful repair interface. Avoid titles claiming the first citation checker or guaranteed correct citations.

## Primary resources

[R1] Wadden et al. 2020. Fact or Fiction: Verifying Scientific Claims. SciFact paper and official data/code. https://aclanthology.org/2020.emnlp-main.609/ ; https://github.com/allenai/scifact

[R2] Min et al. 2023. FActScore: Fine-grained Atomic Evaluation of Factual Precision in Long Form Text Generation. Prior work on atomic factual decomposition; not a dataset automatically included here. https://aclanthology.org/2023.emnlp-main.741/

[R3] Gao et al. 2023. Enabling Large Language Models to Generate Text with Citations. ALCE-related citation evaluation; relevant background, not an additional required benchmark. https://aclanthology.org/2023.emnlp-main.398/

[R4] Crossref. REST API metadata documentation. https://www.crossref.org/documentation/retrieve-metadata/rest-api/

[R5] OpenAlex. API authentication and access. https://help.openalex.org/api/authentication/

[R6] CSE 592 Project Proposal template supplied by the user. Page 1 requests concrete inputs/outputs, one or two primary metrics and baselines; page 2 recommends spending limits, small pilots and input/output inspection. Current course AI-assistance rules must be checked separately.

Final integration criterion: any teammate can install the package, reproduce the controlled experiment from recorded inputs, inspect a cited source passage, accept a justified repair, export it and re-audit the reviewed copy without rewriting another teammate's module.
