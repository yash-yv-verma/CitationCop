# CitationCop

**An integrated local research application for citation auditing and author-reviewed repair.**

Upload a manuscript, inspect its citation mappings, attach source evidence, run an audit, find candidate sources, verify recommendations, review edits, and export a revised copy. The full workflow is implemented. Person 1 and Person 2 improve replaceable implementations; the application does not wait for them to fill empty service stubs.

## Start here

Requires Python 3.11 or newer and internet for the initial Python package installation. No Node installation, GPU, API key, or cloud account is required for the offline workflow.

**Windows:** extract the ZIP and double-click `START_WINDOWS.bat`.

**macOS / Linux:** open a terminal in the extracted `CitationCop` directory and run:

```bash
bash start.sh
```

Open `http://127.0.0.1:8000`. Choose **Open demo project**. Keep the terminal open; Ctrl+C stops the server. The scripts create `.venv`, install the package, and copy `.env.example` to `.env` only when `.env` does not already exist.

For subsequent starts without another installation check:

```bash
# macOS / Linux
.venv/bin/python -m citationcop
```

```powershell
# Windows PowerShell
.venv\Scripts\python.exe -m citationcop
```

Or use manual installation from the project root:

```bash
python -m venv .venv
# Activate the environment for your operating system.
python -m pip install -e ".[dev]"
# Copy .env.example to .env; keep paid/network features disabled initially.
python -m citationcop
```

## Two different operating modes

**Offline literal screen** is a real, deterministic implementation, not hardcoded verdict cards. It parses manuscripts, retrieves evidence, applies narrow exact-match/number/direction rules, identifies citation-needed cues, and runs the complete repair/export workflow. It is deliberately **not represented as LLM semantic verification**. A lexical miss does not prove a citation is unsupported.

**Live LLM verification** calls a configured OpenAI-compatible JSON Chat Completions endpoint. Set the provider, accessible model, credential, current prices, and consent locally. The app supports atomic decomposition, a strong direct judge, and a direct judge with a second review pass. No hosted model is bundled, and no authenticated provider was used to produce the release tests. Remote scholarly adapters are implemented and transport-mocked in tests, not claimed to have been exercised live.

## Included capabilities

| Capability | What this release actually does |
|---|---|
| Manuscript ingestion | Text-based PDF, DOCX, text, Markdown; basic LaTeX conversion. Canonical text is editable and preserved. |
| Citation mapping | Numeric markers/ranges and numbered bibliography; basic in-file LaTeX bibitems. |
| Citation checking | Shared verifier for existing sources, partial support, contradictions, insufficient evidence and unavailable sources. |
| Misplaced / swapped citations | Evidence-checks alternate sources already cited within the same paragraph; requires reciprocal support for a swap. |
| Missing citations | Flags possible citation needs, retrieves candidates, checks evidence and proposes citation additions. |
| Source discovery | Local BM25 search; optional Crossref and OpenAlex search; DOI lookup; provenance-aware import. |
| Metadata | Marker integrity, attached-source DOI mismatches, canonical title/year comparison for matched DOIs. |
| Repairs | Before/after review, accept/reject/undo, conflict detection, citation/reference addition, rechecked wording suggestions. |
| Exports | Audit PDF/JSON, Markdown and newly generated DOCX manuscript, BibTeX, bundled ZIP. |
| Experiments | Fixed-evidence CLI, source-connected splits, frozen prompt/code hashes, macro-F1, false acceptance, clustered bootstrap and paired differences. |
| Operations | Local SQLite, run snapshots, cache, usage records, per-run call caps, estimated daily spending guard. |

## The working demo

All AtlasNet/BeaconNet sources are explicitly invented fixtures. Results are computed by the selected engine. They are **not research findings**. The demonstration includes a partially supported conjunction, a number mismatch, a reciprocal citation swap, an uncited claim with a candidate source, unavailable source text, and an unbound citation marker.

1. Open the demo and inspect the partial-support claim.
2. Choose the **Citation needed** filter, then **Find supporting source**.
3. In **Review & repair**, inspect and accept the three non-overlapping proposed repairs.
4. Preview the reviewed manuscript and export the bundle.
5. Create a reviewed copy, re-audit it, and confirm that the remaining unresolved issues are still visible.

## Configure live services

Edit `.env` in the project root, never in frontend JavaScript. Do not commit `.env`.

```dotenv
LLM_ENABLED=true
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=YOUR_LOCAL_KEY
LLM_MODEL=YOUR_ACCESSIBLE_CHAT_MODEL
LLM_JSON_MODE=true
LLM_TOKEN_PARAMETER=max_completion_tokens
LLM_INPUT_USD_PER_MILLION=YOUR_CURRENT_INPUT_RATE
LLM_OUTPUT_USD_PER_MILLION=YOUR_CURRENT_OUTPUT_RATE
DAILY_LLM_BUDGET_USD=2
MAX_LLM_CALLS_PER_AUDIT=80
```

To make several providers selectable in the audit form (and via `python -m evaluation.run --provider <name>`), set named profiles instead of, or alongside, the `LLM_*` block. A profile is listed only when its key, model and both rates are set:

```dotenv
LLM_ENABLED=true
GEMINI_API_KEY=YOUR_LOCAL_KEY
GEMINI_MODEL=YOUR_GEMINI_MODEL
GEMINI_INPUT_USD_PER_MILLION=YOUR_CURRENT_INPUT_RATE
GEMINI_OUTPUT_USD_PER_MILLION=YOUR_CURRENT_OUTPUT_RATE
# Same four keys with OPENAI_ or ANTHROPIC_ prefixes.
```

Anthropic is reached through its OpenAI-compatible endpoint, which rejects `json_object` mode, so `ANTHROPIC_JSON_MODE` defaults to `false` and the prompts' JSON-only instruction plus server-side validation apply. Each run records the provider and model it used.

Replace rate placeholders with numeric prices from your provider before starting. Some compatible providers require `max_tokens` instead. Do not assume every model supports JSON mode. The technical guide includes local Ollama settings, troubleshooting and a five-example pilot. Restart the app after configuration changes. The interface also requires explicit live-processing consent.

Optional discovery:

```dotenv
ENABLE_EXTERNAL_SEARCH=true
OPENALEX_API_KEY=YOUR_OPTIONAL_KEY
SCHOLARLY_CONTACT_EMAIL=YOUR_CONTACT_EMAIL
```

Metadata is not evidence; many records have no abstract/full text. Attach accessible text before expecting a verification result. External search is disabled for synthetic demo projects.

## Team handoff

Read the two PDFs in `docs/`:

- `CitationCop_App_and_Technical_Guide.pdf`
- `CitationCop_Person_1_and_2_Integration_Roadmap.pdf`

Editable source text is included as `docs/APP_GUIDE.md` and `docs/TEAM_ROADMAP.md`.

The key seam is `citationcop/components.py`:

- **Person 1:** `make_engine()`; implementations in `services/verification.py`, `services/llm.py`, `prompts/`, and research/evaluation work.
- **Person 2:** `make_parser()` and `make_retriever()`; implementations in `services/parsing.py`, `services/retrieval.py`, reference/source identity, and dataset provenance.
- **Person 3:** the application/API, UI, discovery wiring, persistence, repair review, exports and integration.

Contracts live in `models.py` and `ports.py`. Do not return UI-specific dictionaries from parser/verifier/retriever replacements.

## Development and tests

From the repository root, in the activated virtual environment:

```bash
python -m pip install -e ".[dev]"
python scripts/doctor.py
python -m pytest -q
python -m evaluation.run --data examples/evaluation_fixture.jsonl --output runs/pilot_direct.jsonl --method direct --limit 5
```

Prediction files are never overwritten. Use new output paths for later runs. Fixture scores are software checks, not publishable scientific results. See `TEST_REPORT.md` for the actual release validation, including the constrained browser test method and untested live dependencies.

Optional browser test on your own machine:

```bash
python -m playwright install chromium
python scripts/browser_smoke.py
```

The CI definition in `.github/workflows/tests.yml` is supplied for Python 3.11-3.13. Its remote execution is not claimed as part of release validation.

## Important boundaries

This is a **single-user local research app**, not a public-hosting deployment. There is no account system or multi-tenant isolation. Do not expose the server publicly without adding authentication, authorization, upload isolation, TLS and a deployment review.

It does not perform OCR, reliably parse every scientific PDF, support general author-year citation styles, access paywalled full text, exhaustively search the literature, or preserve the original PDF/DOCX layout when editing. Original upload bytes are not stored; keep your original file. Source documents can themselves be wrong: this system checks support relative to inspected evidence, not ultimate truth or misconduct.

LLM assessments may be wrong. Exact-quote checks establish provenance, not entailment. Unavailable evidence remains unassessed. App cost guards are estimates; set provider-side limits too. Manuscripts, source passages, caches and exported bundles can contain sensitive text. Only use material the team is authorized to process. Check the course's AI-assistance policy and disclose supplied code as required; team experiments and conclusions must be genuine.
