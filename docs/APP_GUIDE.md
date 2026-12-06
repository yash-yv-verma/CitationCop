# 1. What you are running

CitationCop connects the complete citation-review workflow: manuscript ingestion, reference mapping, source storage, passage retrieval, existing-citation verification, possible missing-citation detection, local placement/swap checking, candidate discovery, evidence-gated repair proposals, author decisions, export and re-audit. It is a local research application with working implementations behind each integration point, not a frontend awaiting teammate services.

The product and the research study have different scopes. The application retains the full workflow. The primary scientific comparison is narrower: does atomic claim decomposition improve support verification over a strong whole-statement LLM judge when model and evidence are controlled? This release provides an experiment harness, not a demonstrated accuracy improvement.

## Operating modes

| Mode | What it executes | How to interpret results |
| --- | --- | --- |
| Offline literal screen | Actual parsing, BM25 retrieval, narrow exact-sentence/number/direction rules, citation-needed cues, repair and export code. | Useful for installation, demonstrations, integration testing and obvious literal examples. Not semantic LLM verification. |
| Live LLM | Configured JSON Chat Completions calls for decomposition, verification, citation-worthiness and optional rewriting. | Evidence-grounded model judgments requiring review. Provider credentials, consent and current pricing must be configured. |
| Synthetic demonstration | Invented AtlasNet/BeaconNet manuscript and source fixtures processed by the selected engine. | Reproducible workflow example, never a benchmark result or real publication record. |

A finding describes support in the inspected evidence, not whether an author cheated or whether the cited paper's scientific conclusions are true. Exact quotation checks establish that text exists in a stored source; they do not establish that the model interpreted it correctly.

## Intended operating boundary

Run one instance on your own laptop. The launch command binds to 127.0.0.1. Files and run records are kept in local SQLite storage. There are no user accounts, public hosting setup, multi-user permissions, vector database service or background cloud worker to provision. The app itself requires no GPU. A separately configured local LLM has its own hardware requirements.

The supported citation convention is numeric: [1], [1, 3], and ranges such as [2-4]. Basic in-file LaTeX citation conversion is available, but general author-year styles, scanned manuscripts and arbitrary publisher layouts are not promised. The paper and referenced source texts must be accessible to the user.

## Reading route

For first use, follow Chapters 2-6. For live services, read Chapters 7-8 before enabling them. For implementation and teammate handoff, read Chapters 9-11 and the separate integration roadmap. Chapters 12-14 cover verification of the software, limitations, troubleshooting and resources.

# 2. Installation and first launch

## Requirements

Install Python 3.11 or newer. Initial dependency installation needs an internet connection. The release was executed on Linux with Python 3.13; Windows and macOS launch scripts are supplied but were not executed on those operating systems during release validation. No JavaScript build or Node installation is needed to use the app.

Keep the entire extracted CitationCop directory together. Run commands from that directory: configuration is loaded from the local environment/.env, static assets are packaged with the Python app, and evaluation commands refer to repository-relative paths.

## Windows

Extract the ZIP, open the CitationCop folder, and double-click START_WINDOWS.bat. The script creates .venv, checks Python, installs the package, preserves any existing .env, and starts the server. Read errors in the terminal rather than closing it. When the server announces its address, open http://127.0.0.1:8000 in a browser.

For a later start without rechecking installation, run this from PowerShell in the project directory:

```powershell
.venv\Scripts\python.exe -m citationcop
```

## macOS and Linux

Open a terminal in the extracted project directory:

```bash
bash start.sh
```

For a later start, use:

```bash
.venv/bin/python -m citationcop
```

## Manual development installation

Use an activated virtual environment. Activation is operating-system specific; on macOS/Linux use source .venv/bin/activate, and on Windows PowerShell use .venv\Scripts\Activate.ps1. Directly invoking the environment's Python avoids PowerShell activation-policy issues.

```bash
python -m venv .venv
python -m pip install -e ".[dev]"
python scripts/doctor.py
python -m citationcop
```

The install command above must run using the activated environment's Python. Copy .env.example to .env before changing settings. The dev extra adds pytest and Playwright; it is not required for normal use. Doctor checks package/configuration availability without exposing credentials or contacting providers.

Keep the server terminal open. Ctrl+C stops it. To use another port, run python -m citationcop --port 8001. The app stores data in data/ unless CITATIONCOP_DATA_DIR is set. Back up that directory only while the server is stopped; protect the backup because it contains manuscript and source text.

## First success check

Open the overview and select Explore the working demo. A complete offline audit should appear. You should see explicit synthetic-demo and offline-mode banners, claim-level evidence, an issue list, and a Review & repair screen. No paid service is called by this default workflow.

# 3. Walk through the complete demonstration

The demo is designed to exercise every important decision path without a network dependency. AtlasNet and BeaconNet, their sources and their results are invented. The offline engine computes findings from those fixtures; the screens are not static mockups.

## Audit and inspect

On the first claim, AtlasNet improves accuracy and reduces latency [1], the mapped source supplies the accuracy assertion but not the latency assertion. Open the atomic assertions and inspect the exact evidence. The claim should be partially supported, with a pending proposal to retain only the supported assertion.

In the same paragraph, two later statements use each other's citations: the latency assertion cites the accuracy source and the accuracy assertion cites the latency source. The pipeline checks the alternative sources and proposes a reciprocal swap only after both alternative assignments pass its evidence gate. A failed current source by itself never proves a swap.

A numerical example claims 96% accuracy while its tightly matched source says 91%. The offline engine flags this for review. It does not silently rewrite the reported number. Another sentence points to an unavailable source, and a different marker has no parsed bibliography entry. Both remain visible rather than being converted into fabricated semantic judgments.

## Find a missing citation

Choose the Citation needed filter and open the uncited BeaconNet calibration assertion. Select Find supporting source. The app searches the current source library, verifies a small candidate set, and records the results. A candidate with a supported verdict and valid evidence can create a pending citation-addition repair.

For this fixture the new marker is [10], not [4]: the allocator avoids numbers already used anywhere in the document, including dangling [9]. The bibliography entry is also proposed. The synthetic status is preserved in exported references.

## Accept, export and re-audit

Open Review & repair. Review the before/after text and evidence for the partial-support edit, the reciprocal swap and the new citation. Accept all three only after inspecting them. The queue should then show three accepted repairs. Pending and rejected proposals do not alter exported manuscript text.

Preview the reviewed manuscript and choose Export bundle. The bundle contains the original canonical text, reviewed Markdown/DOCX, audit PDF/JSON, bibliography and accepted-edit record. Next select Create reviewed copy & re-audit. This creates a new project with revised canonical text and updated reference mappings; it does not overwrite the original.

Run the new audit. The repaired statements should improve, while genuinely unresolved items such as the number discrepancy and unavailable sources should remain. A useful demo shows this distinction instead of pretending that every issue disappears after clicking Repair.

## Suggested presentation sequence

Show one partial-support claim, one evidence quote, one missing-citation recommendation, the before/after edit, and the re-audited result. State explicitly that this run is an offline synthetic workflow demonstration. Present separately any real held-out LLM experiment performed by the team. Never label the demo's literal-screen outcomes as an accuracy benchmark.

# 4. Audit a real manuscript

## Ingest and validate extraction

Create a new manuscript by uploading a text-based PDF, DOCX, TXT, Markdown or basic LaTeX file, or paste text directly. Inspect the extracted canonical text before interpreting any audit. Check paragraph boundaries, sentence order, numeric citation markers, bibliography entries and whether the correct title was retained.

The original upload bytes are not archived by this release. Keep your original manuscript separately. All edit offsets refer to canonical text, not PDF coordinates or original Word XML. A revised DOCX is newly generated text in a readable layout, not a formatting-preserving patch of the original file.

| Input situation | Required action |
| --- | --- |
| Scanned/image-only PDF | Provide a text version or perform separately reviewed OCR outside this app. Do not treat failed extraction as a clean audit. |
| Two-column or complex layout | Compare canonical reading order with the original and correct/paste text where necessary. |
| Author-year references | Convert a working copy to numeric style or have Person 2 add and test an explicit parser. |
| LaTeX with external .bib/macros | Supply a rendered text-based PDF or an explicit numeric text copy. External bibliography expansion is not implemented. |
| Tables, equations and captions | Check manually; sentence-level extraction and evidence retrieval are not table-reasoning guarantees. |

## Attach and map source evidence

In Source library, upload each referenced document or paste exact source text. Enter its title, authors, year and DOI where available. Enter the manuscript markers it supports, such as 1, 4. A source can map to more than one marker, and more than one source record can map to a marker. Review duplicates carefully; accidental mappings can create misleading support.

Use abstract or excerpt scope honestly for pasted partial text. File uploads are initially tagged full_text; change the source record if the uploaded file is actually an abstract/excerpt. Do not paste an LLM-generated summary and call it source evidence. Page metadata is kept for uploaded PDFs when available.

A title, DOI or search result without inspectable text is metadata_only. It may be a real publication, but the app cannot use that record alone to establish support. Mapping a source does not verify its identity; the source text and bibliographic record must refer to the same work and version.

## Run a bounded pilot

Choose the engine, method, passage count, sentence cap and call cap. Begin with a small number of sentences, especially in live mode. Existing citation checks inspect accessible mapped sources; uncited assertions can be screened for possible citation need. Placement checks only inspect nearby cited alternatives in the same paragraph.

Read the coverage counts and warnings before reading individual labels. A sentence cap, inaccessible source, parsing limitation, provider error or budget stop reduces coverage. The interface deliberately does not provide a misleading overall paper-health percentage.

## Repeat after source corrections

When you attach better evidence or correct a mapping, run a fresh audit. Older audits retain their source snapshots for traceability, and the interface warns when the current sources differ from a run. Do not silently substitute edited source text into an old result. Create a reviewed copy for accepted manuscript changes, then audit that copy.

# 5. Interpret findings and choose a repair

## Verdicts describe inspected evidence

| Verdict | Meaning and appropriate action |
| --- | --- |
| supported | The selected engine judged the assertion supported by accessible evidence. Read the quote, conditions, source identity and scope before relying on it. |
| partial | Some assertions are supported and others are not established. Review each assertion; narrow wording or find additional evidence. |
| contradicted | Inspected evidence conflicts with the assertion. Confirm entities, direction, quantities and experimental conditions. No automatic correction of scientific facts. |
| insufficient | Support was not established in retrieved text. This can be a retrieval or access limitation, not a globally false claim. |
| not_assessed | No usable evidence, no citation, screening exclusion or an interrupted assessment. It is not an unsupported verdict. |
| error | A provider/schema/processing failure prevented a reliable result. Diagnose and rerun rather than substituting a reassuring label. |

Issue codes serve as navigation, not legal or academic misconduct findings. CIT001 indicates possible citation need; CIT002 support not established; CIT003 partial support; CIT004 contradiction; CIT005 possible local misplacement; CIT006 reciprocal swap; CIT007 metadata mismatch; CIT009 unavailable source text; CIT010 an unbound numeric marker. Not every configured issue requires an automatic edit, and code numbers need not be consecutive.

## Available repair paths

**Retain supported assertions.** The atomic method can propose a sentence containing only supported assertions. Check that removing the others does not distort the intended argument. Preserved citation markers are not a guarantee that every individual member of a citation group is necessary or correct.

**Find supporting source.** This checks local/imported candidates against the complete statement. A topically similar paper is not enough. An eligible recommendation must pass the verifier and provide a valid quote. If no candidate passes, upload stronger evidence or revise the claim; do not lower the gate to manufacture a citation.

**Suggest narrower wording.** In live mode this uses the repair prompt, then rechecks the proposed wording before exposing a pending edit. The deterministic mode can keep supported assertions. Rechecking by the same model is a safeguard, not independent ground truth.

**Write my own revision.** An author can propose replacement text. This is marked as an author-supplied edit, not silently certified by the verifier. Re-audit the reviewed copy to assess the new statement.

**Move/swap citations or fix metadata.** These are proposals with exact patch locations. A DOI mismatch may indicate that the wrong file was attached, so it does not trigger a blind bibliography replacement. Canonical metadata replacement is offered only when the compared DOI identity matches.

## Decision rules

Accept applies an edit only to reviewed exports. Reject leaves the original unchanged. Undo returns the repair to pending. Overlapping accepted patches are blocked: undo one competing change or create a combined revision. If the manuscript text changed after the audit, new edits are rejected until it is re-audited. These checks prevent offset drift, but the author still owns the scientific wording.

# 6. Discovery, exports and the review loop

## Search without inventing a reference

Source library searches the local collection with BM25. Optional Crossref/OpenAlex discovery returns canonical metadata and, when available, an abstract. Search is user-triggered, bounded and separately enabled. Import a returned candidate record, inspect its identity, attach accessible evidence if needed, then return to a claim and verify it as a recommendation.

Crossref exposes scholarly metadata; an indexed DOI record is not proof that its source supports a manuscript claim. OpenAlex access and rate rules can change; use the current provider documentation rather than assuming a fixed quota. [R2-R3] Neither adapter bypasses paywalls or automatically retrieves arbitrary full-text URLs.

The year filter can restrict discovery for historical citation-recommendation studies. Local records with unknown years are excluded when a year cutoff is requested. This app does not claim exhaustive literature coverage or determine a uniquely obligatory seminal citation. Discovery results are suggestions to review.

## What each export contains

| Output | Contents and boundary |
| --- | --- |
| audit.json | Run configuration, immutable canonical manuscript/source snapshots, evidence, verdicts, issues, decisions and provenance. May contain sensitive text. |
| audit_report.pdf / .md | Human-readable audit, coverage/limitations, claims, quotations, issues and decisions. |
| original_canonical.txt | Parsed text before accepted edits, not original uploaded PDF/DOCX bytes. |
| reviewed_manuscript.md / .docx | Only accepted patches and reference additions. DOCX is a new layout. |
| references.bib | BibTeX records for sources used in findings/accepted repairs; missing metadata is not invented. User-supplied or synthetic records are labelled. |
| accepted_repairs.json | Machine-readable author decisions and patches. |

The ZIP export bundles these items. Individual PDF, JSON, BibTeX, Markdown and DOCX endpoints are also available. Bibliography output is intentionally generic; an author must reconcile venue-specific formatting, preprint/journal versions and complete metadata before submission.

## Safe iteration

Original project -> audit -> pending proposals -> author decisions -> reviewed copy -> new audit.

This sequence preserves the original and makes improvements inspectable. A new audit is not expected to erase inaccessible-source warnings automatically. Selecting a new project resets filters so a previous Citation needed filter does not hide its results. Run history shows configuration and coverage differences; it is not a substitute for a controlled benchmark.

## Storage and deletion

The local database holds projects, source texts, audits, candidates, jobs, cache and usage information. The application does not save raw uploaded files. Deleting a project removes its records and clears shared cached text/textual usage details; numerical usage information remains so spending guards cannot be reset by deleting a manuscript. Secure deletion of SQLite pages or operating-system backups is not guaranteed. Stop the server before moving or backing up data/.

# 7. Enable live model verification

## Provider configuration

The app calls an OpenAI-compatible /chat/completions endpoint using httpx. It requests a JSON object, then validates the response against Pydantic schemas and exact source quotations. JSON mode alone does not guarantee schema adherence or factual correctness. [R1] An API-compatible service may support different model parameters; the app does not assume universal provider/model compatibility.

Copy .env.example to .env. Keep keys out of source code, screenshots and shared exports. Edit locally, then restart the server. Replace every placeholder below with actual account settings; prices must be positive numbers for a remote paid provider.

```dotenv
LLM_ENABLED=true
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=YOUR_LOCAL_KEY
LLM_MODEL=YOUR_ACCESSIBLE_CHAT_MODEL
LLM_JSON_MODE=true
LLM_TOKEN_PARAMETER=max_completion_tokens
LLM_MAX_OUTPUT_TOKENS=1400
LLM_INPUT_USD_PER_MILLION=YOUR_CURRENT_RATE
LLM_OUTPUT_USD_PER_MILLION=YOUR_CURRENT_RATE
DAILY_LLM_BUDGET_USD=2
MAX_LLM_CALLS_PER_AUDIT=80
```

Some compatible services use max_tokens instead of max_completion_tokens. Select the parameter accepted by the chosen model. The configured model must support the response format and output budget. If JSON mode is unsupported, LLM_JSON_MODE=false omits that field, but responses must still satisfy the app's JSON schema. Do not disable validation.

Settings must show live readiness, and the audit dialog requires explicit consent to send selected manuscript/evidence text. The app does not send a whole file as an attachment; it sends bounded extracted strings and source passages. Check the provider's retention and institutional data rules before processing unpublished work.

## Local model option

A separately installed and running local service such as Ollama can expose an OpenAI-compatible endpoint. [R4] This release does not install the service, download weights or establish hardware suitability. Configure a model already available in that service:

```dotenv
LLM_ENABLED=true
LLM_LOCAL=true
LLM_BASE_URL=http://localhost:11434/v1
LLM_MODEL=YOUR_INSTALLED_MODEL
LLM_API_KEY=
LLM_TOKEN_PARAMETER=max_tokens
LLM_JSON_MODE=true
```

Local HTTP is accepted only for loopback when local mode is explicit. A local model may still fail JSON/schema or reasoning tasks. Zero hosted-token cost does not mean zero hardware or engineering cost. Use the same evidence and validation gates as remote mode.

## First live pilot

Use a nonconfidential real project with a few mapped evidence passages. Run at most five relevant statements first. Inspect raw outputs only with appropriate consent and local logging safeguards. Check quotes, labels, token usage, price configuration and the provider dashboard. Then increase the workload deliberately. Live LLM access was not authenticated during release testing; this local pilot is required before relying on a chosen provider.

# 8. Budget, privacy and operational safeguards

The course template explicitly recommends small pilots, spending limits and inspection of model inputs/outputs before full experiments. [R7] CitationCop implements request caps, a local usage ledger and a configurable estimated daily budget, but these are not a substitute for provider-side limits.

## How spend is counted

Before a new model request, the client reserves a conservative allowance using serialized input size, configured output-token cap and configured per-million-token rates. Successful responses reconcile recorded usage when the provider reports it. Failed or uncertain requests retain a reservation because a request may have been billed despite a timeout or invalid response. No automatic retry silently doubles the cost.

The app uses its per-run cap and global configured cap together. Identical calls can return cached outputs without another network request. That lowers actual use but means repeated cached runs are not independent model samples. Document cache status in experiments. Reservations and rate estimates may differ from provider accounting, particularly for model-specific reasoning/caching charges.

## Planning a budget

Measure cost on 5-10 representative examples, including decomposition, verification, uncited screening, alternative-source checks and recommendations. Estimate a full run from observed calls/tokens, not just the number of citations. Keep the primary benchmark's evidence fixed to make costs comparable.

As a planning example, at hypothetical rates of $1 per million input tokens and $4 per million output tokens, a request with 3,000 input and 300 output tokens costs $0.0042. Three thousand such requests would cost $12.60 before retries or other charges. These are arithmetic examples, not current model prices or a promised project bill.

A possible team envelope is a $5 pilot approval, a $25 main-study allocation, a $20 ablation reserve and a $10 contingency. That is a suggested $60 cap, not a requirement or estimate guaranteed by this app. With a suitable local model/API credit, cash spending may be lower. Set an account hard limit where available and reconcile actual bills.

## Data boundaries

Default mode has no external calls. Enabling scholarly discovery transmits search queries/DOIs to the selected scholarly service. Enabling live LLM mode transmits selected claims, context and evidence to the configured endpoint. Metadata checks are not permission to upload copyrighted or confidential manuscripts.

Keys stay in environment settings and are not exposed through /api/config. Raw prompt/response text logging is off by default; hashes and token/cost metadata are recorded. Caches and audit snapshots still contain manuscript/source content. Exported JSON and ZIP bundles therefore require the same care as the original paper.

## Local web safeguards and remaining risks

The app binds to loopback, validates host headers, rejects cross-origin writes, requires X-CitationCop: 1 for state-changing API requests, escapes rendered text and uses a content-security policy. These protections do not create authentication or multi-tenant isolation. Do not expose this server to the Internet. Untrusted source text is treated as evidence, not instructions, in prompts, but adversarial prompt-injection resistance is not established by this release.

# 9. Architecture and the shared workflow

## Component map

| Layer | Main files | Responsibility |
| --- | --- | --- |
| Browser | static/index.html, style.css, app.js | Workspace, forms, evidence review, decisions, polling and exports. No client-side secrets. |
| API | app.py, models.py | Request validation, project/source operations, jobs, history, edit safety and downloads. |
| Factory seam | components.py, ports.py | Replace P1/P2 implementations without changing UI endpoints. |
| Ingestion | services/parsing.py | File extraction, canonical text, sentences, numeric citations and reference records. |
| Retrieval | services/retrieval.py | Offset-preserving chunks, BM25 evidence and source ranking. |
| Reasoning | services/verification.py, llm.py, prompts/ | Atomic/direct methods, citation-worthiness, exact-quote validation and model transport. |
| Orchestration | services/pipeline.py | Full audit, local citation reassignment, recommendation and rechecked repair proposals. |
| Repair/output | services/repairs.py, exports.py | Patch validation, acceptance, reference addition, PDF/DOCX/JSON/BibTeX export. |
| Persistence | storage.py, config.py | SQLite objects/cache/usage and environment configuration. |
| Study tools | evaluation/ | Data adapter, connected splits, frozen configurations, predictions and metrics. |

## End-to-end sequence

1. A file or pasted text becomes a ParsedDocument. The API stores canonical text and source mappings.
2. An audit snapshots inputs/options, queues one local worker and reports progress to the UI.
3. The pipeline resolves numeric markers to accessible Source objects and retrieves passages using the original statement.
4. Atomic mode decomposes the assertion; direct mode evaluates the whole assertion with an explicit all-clauses prompt. Both use the same evidence retrieval basis.
5. The verifier validates structured outputs and quotation provenance, then aggregates labels. Missing evidence and provider failures remain explicit.
6. Nearby alternatives reuse the verifier for misplacement/swap checks. Recommendations reuse it on discovered/imported candidates.
7. Proposed repairs are offset-checked, stored as pending and reviewed by the author. Accepted patches are applied from right to left to avoid position drift.
8. Exports and a reviewed-copy fork preserve traceability; a new audit assesses the revised text.

The front end uses vanilla JavaScript and local static files to avoid a Node toolchain. FastAPI handles HTTP/uploads and schema-validated objects. [R5] SQLite keeps the app portable. BM25 is implemented locally; no vector-database subscription is hidden in the setup. These are implementation choices for this release, not claims that this stack is universally optimal.

## Job semantics

The server runs a single local worker. A project with an active audit cannot be modified concurrently through the normal edit routes. On restart, queued/running jobs are marked interrupted rather than presented as completed. This is not a distributed task queue or a durable resumable worker system. Large corpus processing should use the evaluation CLI and explicit checkpoints instead of expanding the interactive app indiscriminately.

# 10. Data contracts and repair integrity

The canonical definitions are in citationcop/models.py. Services should return these models, not UI-shaped dictionaries. Pydantic rejects unexpected fields for the strict contracts. Source and citation IDs are identifiers, not array positions or display titles.

## Key records

| Record | Important fields and invariant |
| --- | --- |
| ParsedDocument | text, title, sentences, references, bibliography_start, warnings, format. Every sentence/reference offset is measured against text. |
| Source | id, title, text, authors, year, doi, ref_ids, scope, origin, pages, metadata_verified, synthetic. Metadata-only is not evidence. |
| Evidence | id, source_id, text, start, end, page, scope, score. Source text[start:end] must equal evidence text. |
| Verdict | claim, label, reason, quotes, limitations, engine. Evidence-dependent results need valid quote provenance. |
| Quote | evidence_id, source_id, text, start, end. Quote offsets refer to stored source text, not a PDF bounding box. |
| Repair | id, issue_id, kind, patches, additions, evidence_source_ids, status, warning. Only accepted patches alter exports. |

Example evidence/verification values below are invented contract examples, not real research data:

```json
{
  "id": "ev_example_0",
  "source_id": "src_example",
  "text": "AtlasNet improves accuracy.",
  "start": 0,
  "end": 27,
  "page": 1,
  "scope": "excerpt",
  "score": 2.4
}
```

The score is a retrieval ranking value, not a calibrated probability. Do not display it as 94% confidence. The source must contain the quoted 27-character string at those offsets.

## Offset-safe edits

A patch contains start, end, before and after. Before accepting it, the server checks the original document slice and verifies it does not overlap accepted patches. Swaps can contain two patches in one repair; acceptance is atomic at the repair level. Reference additions allocate unused markers and store source IDs, so exports derive bibliographic text from stored records rather than asking an LLM to invent a citation.

A source snapshot is copied into the audit. Recommendations can add additional snapshots to the same audit as needed. If the active library later changes, the previous quote still opens its original snapshot. Metadata identity verification and semantic support remain separate fields/processes.

## Schema evolution

New P1/P2 models should preserve the existing labels, IDs and coordinate system. Add new fields only through a coordinated schema version change with API/export/UI tests. Do not reuse supported to mean topically relevant, and do not reinterpret insufficient as contradicted. Do not move a sentence boundary without rebuilding and re-auditing the document.

# 11. API, repository and extension points

Start the app and open /docs for the generated API schema. State-changing API calls require X-CitationCop: 1. The UI supplies it automatically; a plain curl command or Swagger Try request needs that header. This is a local request guard, not a user identity token.

| Route group | Operations |
| --- | --- |
| /api/projects | List/create projects; upload via /api/projects/upload; retrieve, delete or replace a project's manuscript. |
| /api/projects/{pid}/sources | Add/upload/edit/delete sources; assign markers using the /mapping suffix. |
| /api/projects/{pid}/search | Search local, Crossref or OpenAlex; import returned candidates through /sources/import. |
| /api/projects/{pid}/resolve-doi | Look up a DOI and return a server-held import candidate. |
| /api/projects/{pid}/audits | Launch/list audits; /api/jobs/{jid} reports progress; /api/audits/{aid} returns a snapshot. |
| /api/audits/{aid}/recommendations | Verify a bounded candidate set and create eligible pending citation additions. |
| /api/audits/{aid}/rewrites | Propose and reverify narrower wording. |
| /api/audits/{aid}/custom-repairs | Add explicitly author-written replacement text. |
| /api/audits/{aid}/repairs/{rid} | Accept, reject or return a proposal to pending. |
| /api/audits/{aid}/preview | Preview accepted edits; /fork-reviewed creates a new project. |
| /api/audits/{aid}/export/{format} | Download zip, pdf, json, bib, md or docx. |

## Example local API call

```bash
curl -X POST http://127.0.0.1:8000/api/demo \
  -H 'X-CitationCop: 1'
```

Use double quotes for headers in shells that require them. File upload endpoints use multipart form data. Audit launch returns a job ID and audit ID before the result is available; poll the job, then retrieve the audit. A missing source does not imply a failed HTTP request, while invalid state transitions return explicit errors.

## Replacing core services

Person 1 changes make_engine() in components.py and maintains decompose, verify, citation_needed, repair_text and VERSION. Person 2 changes make_parser()/make_retriever() and maintains parse, retrieve, rank_sources and VERSION. The separate roadmap describes exact work packages and acceptance checks.

The research CLI invokes the same engine factory as the app, so improvements must not be implemented only in a notebook. Its fixed evidence bypasses retrieval intentionally to isolate verification. A retrieval experiment can be added separately after the main study is stable.

## Deliberate non-dependencies

The package does not require React, FAISS, GROBID, a hosted database or a paid search subscription. A teammate may add a better parser or dense retriever behind the factory, but should retain the tested baseline and avoid requiring a new service merely to open the demo. Dataset downloads and model weights are not bundled; confirm their licenses and terms separately.

# 12. Tests, experiments and release evidence

## What was executed

The release's 78 Python/API tests passed on Linux/Python 3.13. They cover parsing, offsets, numeric ranges, source uploads, quote validation, offline/live orchestration with mocked transports, candidate gates, reciprocal swaps, metadata repair, patch conflicts, exports, budgets/cache, source-disjoint splitting and clustered metrics. Package installation and Python-3.11 syntax checks passed. The JavaScript syntax check passed.

The browser UI was rendered in Chromium and exercised against the real FastAPI backend through an in-process ASGI fetch bridge because this build environment blocks browser URL navigation. The workflow tested demo audit, candidate verification, three accepted repairs, export response, preview, source search, history/settings, reviewed-copy creation, re-audit and mobile horizontal overflow. There were no JavaScript errors. Actual HTTP server startup/health was checked separately. Native browser navigation/download on a user's laptop remains a user smoke test.

No authenticated LLM call, paid billing transaction, live scholarly query from the app, cloud deployment, Windows/macOS runtime or real accuracy benchmark is claimed by these tests. TEST_REPORT.md contains the detailed validation record. Passing mocked integration tests is not evidence of scientific reliability.

## Run the checks yourself

```bash
python -m pip install -e ".[dev]"
python scripts/doctor.py
python -m pytest -q
python -m playwright install chromium
python scripts/browser_smoke.py
```

The last two commands need browser-download/network capability. They are optional for ordinary app use. The bundled CI configuration targets Python 3.11-3.13 but must be run in the team's repository to establish its actual status.

## Exercise the experiment harness

```bash
python -m evaluation.run \
  --data examples/evaluation_fixture.jsonl \
  --output runs/fixture_direct.jsonl \
  --method direct --limit 5
```

Use a new filename for each run; outputs are protected against overwrite. This fixture verifies plumbing only. The offline direct method is not the strong direct LLM baseline; use --engine live and explicit consent for real model comparisons after configuration.

The supplied SciFact adapter converts labelled input into fixed claim/abstract pairs, not the full official retrieval task. SciFact provides scientific claim/evidence labels and rationale annotations; it does not automatically provide the partial-support labels needed for the overclaim hypothesis. [R8] The roadmap specifies paper-disjoint splits, a small manually checked partial-support extension, frozen prompts, paired tests and honest limitations.

# 13. Troubleshooting and known limits

| Symptom | Check and corrective action |
| --- | --- |
| Python/pip command fails | Confirm Python 3.11+, use the virtual environment's executable, and run from the project root. Initial package installation needs internet. |
| Port 8000 is occupied | Stop the earlier instance or run python -m citationcop --port 8001. |
| Live mode is unavailable | Check LLM_ENABLED, model, key/local mode and positive numeric remote rates; restart after editing .env. |
| Provider HTTP error | Check accessible model, endpoint, JSON mode, max_tokens vs max_completion_tokens and account limits. No automatic retry occurred. |
| JSON or output-limit error | Inspect the failed pilot; choose an adequate output cap/model or shorten evidence. Do not convert an error into supported. |
| Budget reached | Reconcile provider usage, reduce work or approve an explicit budget change. Do not delete data simply to evade the guard. |
| No citations are parsed | Inspect numeric style and bibliography extraction. Author-year styles are not supported by the default parser. |
| Source appears unavailable | Map the correct marker and supply nonempty evidence text; a DOI/title alone is insufficient. |
| Search result has no evidence | Import metadata, then upload/paste licensed accessible source text. Do not infer support from the title. |
| Repair returns conflict | Undo the overlapping accepted repair or propose one combined revision. Re-audit after manuscript changes. |
| Old run differs from library | Expected: audits preserve immutable input snapshots. Run a new audit. |
| PDF text is empty/garbled | Use a text-based version or manually reviewed extraction; OCR and complex-layout fidelity are outside this build. |

## Hard limits and explicit coverage

Uploads are capped at 15 MB, PDFs at 80 pages, manuscript text at 180,000 characters, source text at 250,000 characters, source records at 80 and audit sentences at 250. The default audit cap is 100 sentences. Exceeding supported sizes produces an error or explicit partial-run warning rather than a claim that the whole paper was verified.

The request-size guard also bounds serialized model input. A large passage set can fail the guard even when the manuscript itself is within limits. Reduce the passage count or chunk sizes thoughtfully; deleting essential evidence merely to fit a context window can invalidate conclusions.

## Scientific and product limits

Retrieval can miss relevant passages. Decomposition can drop qualifications or change meaning. Metadata can identify the wrong version. A source may report a finding only for a specific population, baseline or dataset. Citation groups are assessed using their accessible evidence together; a supported group does not establish that each individual reference is necessary. Placement checks are local, not a global citation-assignment optimizer.

The app flags possible citation needs, not all unstated assumptions or missing seminal literature. It does not perform plagiarism/AI-authorship detection. No probability is calibrated or displayed as an assurance of correctness. These limitations are reasons to review evidence and run a careful study, not reasons to erase useful functionality.

# 14. Resource notes and release checklist

The application implementation is documented from the source code in this package. External references below support specific technology/dataset descriptions; they are not evidence that the application's accuracy has been validated. Provider documentation was checked for this release; recheck access and pricing when you configure an account.

[R1] OpenAI. Structured model outputs / JSON mode documentation. https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat

[R2] Crossref. REST API documentation. https://www.crossref.org/documentation/retrieve-metadata/rest-api/

[R3] OpenAlex. Authentication and API access. https://help.openalex.org/api/authentication/

[R4] Ollama. OpenAI compatibility documentation. https://github.com/ollama/ollama/blob/main/docs/api/openai-compatibility.mdx

[R5] FastAPI. Request files and static files. https://fastapi.tiangolo.com/tutorial/request-files/ and https://fastapi.tiangolo.com/tutorial/static-files/

[R6] pypdf. Extracting text and extraction limitations. https://pypdf.readthedocs.io/en/5.7.0/user/extract-text.html

[R7] CSE 592 Project Proposal template supplied by the user, Appendix, page 2: small cost pilots, service spending limits and model-input/output inspection. The supplied template is course guidance, not a live guarantee of provider free tiers.

[R8] Wadden et al. 2020. Fact or Fiction: Verifying Scientific Claims. EMNLP. https://aclanthology.org/2020.emnlp-main.609/ and author repository https://github.com/allenai/scifact

## Before the team's first real-paper demonstration

Confirm that everyone can launch the offline app. Use one licensed/nonconfidential real paper in numeric style, inspect its extracted text, map at least three genuine references and review source scope. Run a five-example live pilot before a full audit. Compare reported usage with the provider account. Preserve one success case and one unresolved case rather than selecting only reassuring screens.

Before submission, confirm the course's AI-assistance and collaboration rules, disclose supplied implementation help as required, and make sure teammates understand the code they claim as their contribution. Keep demo screenshots, test outputs and actual research results separate. Remove .env, private papers and data/ before sharing the repository.

The completion criterion is a traceable author workflow: a claim is inspected against real accessible evidence, an issue is explained, a proposed change is reviewed, and the exported revision can be audited again. Scientific conclusions about decomposition require the separate held-out experiment, not just a polished interface.
