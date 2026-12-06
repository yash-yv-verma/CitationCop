# CitationCop 1.0 - release validation

Validation date: 2026-11-04. This report describes software validation, not measured citation-verification accuracy.

## Executed checks

| Check | Result / interpretation |
| --- | --- |
| Python/API tests | **78 passed** under Linux / Python 3.13.5. `python -m pytest -q --disable-warnings`. |
| Package install | Editable installation succeeded in the available environment with dependencies already installed. |
| Clean ZIP extraction | Manifest hashes verified; imports resolved from fresh extracted source; all 78 tests passed again. Extracted app completed audit, recommendation, accepted repair and export; fresh HTTP process served health and UI HTML. No fresh dependency download was tested. |
| Python compatibility syntax | All package, evaluation and test Python files parsed using Python 3.11 grammar. Actual Python 3.11/3.12 runtime execution was not performed. |
| JavaScript syntax | `node --check citationcop/static/app.js` passed. Node is a validation tool only, not an app runtime requirement. |
| HTTP startup | A fresh local app process answered `/api/health`; terminated afterward. |
| Experiment CLI | Fixed-evidence fixture runs, source/lineage split, code/prompt freeze and paired-bootstrap metrics completed on invented fixtures. No fixture metrics are presented as research results. |
| Browser-rendered workflow | Chromium executed the real application JavaScript and CSS against the actual FastAPI API through an in-process ASGI fetch bridge. No JavaScript errors. |
| Browser flow exercised | Overview -> demo audit -> candidate verification -> three accepted repairs -> export response -> manuscript preview -> source search -> history -> settings -> reviewed-copy creation -> re-audit. Mobile width checked for horizontal overflow. |
| Export payload | ZIP export returned HTTP 200 and valid content; API tests inspect PDF, DOCX, BibTeX, JSON and accepted-edit behavior. A generated four-page audit PDF and one-page reviewed DOCX were also rendered and visually inspected. |
| Documentation | App/technical guide and team roadmap rendered to PDFs and visually reviewed; source Markdown is included. |

## Browser-test limitation

The managed build environment blocks browser URL navigation. Its policy was not modified. A separate DOM/ASGI harness loaded the actual local HTML/CSS/JavaScript and bridged fetch to FastAPI TestClient. The export response was exercised through the API rather than a native browser download. Ordinary HTTP server startup was verified independently. This tests the integrated UI logic but does not establish native browser navigation/download behavior in this environment.

The portable `scripts/browser_smoke.py` is included for a normal machine. It launches a temporary local server, uses ordinary navigation and downloads, checks the same workflow, and stops the server. It requires Playwright and an installed browser. Run it after installation to complete that platform-specific check.

## Coverage of the automated tests

- Numeric citation parsing/ranges, canonical sentence offsets, bibliography mapping, DOI normalization, basic LaTeX, PDF and DOCX extraction.
- Deliberately unsupported image-only PDFs, size/coverage safeguards, source upload author/year retention.
- Literal support, tightly matched numerical/direction conflicts, unsupported conjunctions, unavailable evidence and metadata-only records.
- Structured model output validation, fabricated/non-contiguous quotations, decomposition guard fallback and failure precedence in aggregation.
- End-to-end auditing, reciprocal swaps, canonical metadata comparison/repair, evidence-gated recommendation, conflict/stale-offset checks, reviewed-copy re-audit.
- Provider/candidate transport mocks, error handling, no hidden retries, caches, spending reservations and secret-free public configuration.
- HTTP contracts, cross-origin/write-header guards, exports and project/source operations.
- Source-paper connectivity, shared claim-lineage separation, leakage rejection, abstention accounting and paired group bootstrap.

## Explicitly not established

No authenticated hosted LLM request or actual provider charge was made. Crossref/OpenAlex app adapters were transport-mocked; no claim is made that their live access/rate behavior was tested in the packaged app. No scientific accuracy benchmark, human user study, calibration study, exhaustive robustness test, production security audit, load test, cloud deployment or multi-user isolation test was performed.

Windows/macOS launch scripts are supplied but were not run on those operating systems. The CI workflow is supplied, not represented as having already passed on a remote service. Provider capabilities, prices, data terms and model availability must be checked by the team before live use.

## Reproduce locally

From the project root, in an activated Python environment:

```bash
python -m pip install -e ".[dev]"
python scripts/doctor.py
python -m pytest -q
python -m playwright install chromium
python scripts/browser_smoke.py
```

Do not enable paid services for unit tests. Use a small, separately approved real-provider pilot after these checks. Team research results must be computed on their own documented data/splits and clearly separated from the synthetic demonstration.
