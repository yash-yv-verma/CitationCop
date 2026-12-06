# How to check and rerun CitationCop experiments

Two modes:

1. **Offline check (free)** — confirm the saved v2 results still match the code and data.  
2. **Live rerun (paid)** — regenerate predictions with Claude. Only do this if you change prompts/code *or* need a fresh provider run.

## 0. Environment

```bash
cd "/path/to/CitationCop"
python3.13 -m venv .venv   # if needed
source .venv/bin/activate
python -m pip install -e ".[dev]"
# .env must stay local (gitignored). Need ANTHROPIC_* for live runs.
python scripts/doctor.py
python -m pytest -q
```

Expected: **85 passed**.

## 1. Offline result check (do this before the poster/report)

Requires local `data_eval/` and `runs/scifact_claude/test_*_v2.jsonl` (already produced on Yash’s machine).

```bash
python scripts/check_experiment.py
```

This confirms:

- freeze hashes match the current tree  
- SciFact split is reproducible (`pairs.jsonl`, seed 42)  
- direct/atomic v2 files have 225 matching IDs, no errors, quotes present  
- `docs/results/scifact_claude_comparison_v2.json` recomputes identically  

If it fails because code changed: **do not silently edit test predictions**. Create `frozen_v3`, amend `docs/experiment_plan.md`, and decide whether a live retest is required.

Recompute metrics only (also free):

```bash
python -m evaluation.analyze \
  --run direct=runs/scifact_claude/test_direct_v2.jsonl \
  --run atomic=runs/scifact_claude/test_atomic_v2.jsonl \
  --primary direct \
  --output runs/scifact_claude/comparison_v2_repro.json
```

## 2. Rebuild SciFact data (if `data_eval/` is missing)

```bash
mkdir -p data_raw data_eval
cd data_raw && curl -sL https://scifact.s3-us-west-2.amazonaws.com/release/latest/data.tar.gz | tar xz && cd ..
python -m evaluation.prepare_scifact \
  --claims data_raw/data/claims_train.jsonl \
  --corpus data_raw/data/corpus.jsonl \
  --output data_eval/scifact_train_pairs.jsonl --confirm-labelled
python -m evaluation.prepare_scifact \
  --claims data_raw/data/claims_dev.jsonl \
  --corpus data_raw/data/corpus.jsonl \
  --output data_eval/scifact_dev_pairs.jsonl --confirm-labelled
cat data_eval/scifact_train_pairs.jsonl data_eval/scifact_dev_pairs.jsonl > data_eval/pairs.jsonl
python -m evaluation.split --input data_eval/pairs.jsonl --output-dir data_eval/split --seed 42
```

`data_raw/` and `data_eval/` are gitignored. Expect test **225**, dev **249**, train **742**.

## 3. Live pilot (always before a full paid run)

```bash
mkdir -p runs/scifact_claude
python -m evaluation.run --data data_eval/split/dev.jsonl \
  --output runs/scifact_claude/pilot_direct_NEW.jsonl \
  --engine live --provider anthropic --method direct \
  --limit 5 --max-calls 40 --consent-live --sleep 0.5
python -m evaluation.run --data data_eval/split/dev.jsonl \
  --output runs/scifact_claude/pilot_atomic_NEW.jsonl \
  --engine live --provider anthropic --method atomic \
  --limit 5 --max-calls 40 --consent-live --sleep 0.5
```

Inspect JSONL: labels, quotes, cost in `.meta.json`. Budget: cents, not dollars.

## 4. Freeze, then full test (expensive ≈ $3+)

Only after prompts/code are final:

```bash
python -m evaluation.freeze --output runs/scifact_claude/frozen_v3.json
# Record the new freeze in docs/experiment_plan.md Amendments.

python -m evaluation.run --data data_eval/split/test.jsonl \
  --output runs/scifact_claude/test_direct_v3.jsonl \
  --engine live --provider anthropic --method direct --limit 0 \
  --max-calls 2500 --consent-live --allow-test \
  --frozen-config runs/scifact_claude/frozen_v3.json --sleep 0.4

python -m evaluation.run --data data_eval/split/test.jsonl \
  --output runs/scifact_claude/test_atomic_v3.jsonl \
  --engine live --provider anthropic --method atomic --limit 0 \
  --max-calls 2500 --consent-live --allow-test \
  --frozen-config runs/scifact_claude/frozen_v3.json --sleep 0.4

python -m evaluation.analyze \
  --run direct=runs/scifact_claude/test_direct_v3.jsonl \
  --run atomic=runs/scifact_claude/test_atomic_v3.jsonl \
  --primary direct --output runs/scifact_claude/comparison_v3.json
```

Notes:

- Runner **refuses to overwrite** existing prediction paths — pick a new filename.  
- Identical requests hit the **response cache** (same model/prompt/input) and cost $0.  
- `DAILY_LLM_BUDGET_USD` / `MAX_LLM_CALLS_PER_AUDIT` in `.env` must be high enough (experiment used 25 / 2500).  
- Do **not** open the test set for prompt tuning.

## 5. What Varada needs (no rerun required)

Already prepared under `docs/varada/`:

- `docs/varada/README.md` — file index  
- `docs/varada/handoff_varada.md` — narrative + tables  
- `docs/varada/poster_edit_guide_varada.md` — poster edits  
- `docs/varada/poster_audit.md` — Q&A / overclaim risks  
- `docs/results/*_v2*` — metrics JSON  
- `docs/experiment_plan.md` — design notes  

Canonical headline numbers:

| Method | Macro-F1 | False accept | Δ CI |
| --- | --- | --- | --- |
| Direct | 0.750 | 1.4% | — |
| Atomic | 0.757 | 1.4% | [−0.021, 0.031] |

## 6. App smoke (optional)

```bash
python -m citationcop
# open http://127.0.0.1:8000 → Open demo project (offline, free)
```

Live audits in the UI use the same engine/prompts as evaluation when provider=anthropic.
