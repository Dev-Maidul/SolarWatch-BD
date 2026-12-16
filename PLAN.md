# SolarWatch BD | 14 implementation milestones

**Question** — On this Dhaka rooftop, when does one panel persistently underperform its paired reference, and how much does weather information improve our ability to estimate expected output?

Two linked studies. (A) Describe observed paired differences and inspection candidates. (B) Estimate expected output on the reference panel and test detection on known, injected changes. Keep the paired and single-panel scenarios separate. A negative finding about ML is an acceptable outcome.

## Week 1 | Build trustworthy data and a baseline

### Day 1 — Bootstrap
Run `python3 scripts/preflight.py`. Inspect `git status` and `git rev-parse --show-toplevel`. Initialise Git on main if appropriate. Prefer Python 3.11 or 3.12 in .venv. Create pyproject.toml, src/solarwatch, tests, configs, app and reports. Start with pandas, NumPy, pyarrow, scikit-learn, plotly, streamlit and pytest. Add dependencies only as needed. Do not require XGBoost on M1. Configure Ruff. Add one deterministic fake paired-day fixture with a noon drop, gap and duplicate. Start a Makefile with help, setup, lint and test targets.

**Pass** — fresh virtual environment imports the package, a fixture test passes and raw files are ignored by Git. Record versions.

### Day 2 — Acquire data
Read DATA.md. Check local ZIP/CSV files first. Visit the primary landing page, inspect public file links or current documented Mendeley API. Implement a repeatable download or local-import command with timeout, retries, checksum, caching and partial-file recovery. Validate content before extraction. Reject HTML, absolute paths, traversal, symlinks and suspicious expansion. Keep original files immutable. Write a local manifest of relative names, URLs without private query strings, version, SHA-256, sizes and retrieval date. Summarise the actual file count in reports/data_audit.md. Open files from the beginning, middle and end. If access fails, give the user the exact manual path in README and continue fixture work.

**Pass** — re-running reuses validated files, a corrupt archive fails cleanly, and the actual headers are documented. No dummy download URLs.

### Day 3 — Parse and normalise
Check encoding, delimiter, units, timestamps, date formats and panel identity against documentation. Handle daily wide or long files through explicit config. Normalise to one row per timestamp and panel. Keep source file, source row, time, panel ID, maintenance role where verified, measured and derived fields and quality flags. Write data/processed/observations.parquet. Document source-to-output mapping in docs/data_dictionary.md.

**Pass** — counts reconcile from raw through rejected and duplicate rows. Unknown schemas fail visibly. Tests cover ambiguous dates, missing columns, numeric coercion and duplicate conflicts.

### Day 4 — Audit before modelling
Check missed days, cadence, outliers, repeated timestamps, clock resets, flat lines and implausible values. Preserve anomalies for investigation. Use common valid timestamps for comparisons. Report how much data each filter removes. Plot a calendar of coverage and selected daily traces. Mark intervals with too little data as unknown. Never fill across nights or split boundaries.

**Pass** — reports/data_audit.md includes counts, date range, per-panel coverage, exclusion rules and at least two labelled figures. Test missing and zero readings separately.

### Day 5 — Paired reference
Use 15-minute windows with coverage checks, for example at least 80% of expected shared observations. For intervals with enough reference output, compute the signed relative gap as (reference − comparison) / reference. Keep negative gaps. Document and test low-reference cutoffs against the actual units. For daily energy in Wh, integrate valid power over elapsed hours with a maximum gap rule, avoiding overnight bridges. Use a ratio of matched energy sums for daily relative gaps. Current-only fallback uses no Wh claims. Plot both panels, daily differences and coverage by month.

**Pass** — hand-check a tiny known example including a zero denominator and irregular intervals. Report descriptive results without attributing all differences to dirt.

### Day 6 — Design evaluation
Split by whole local dates, roughly earliest 60% training, next 20% validation, final 20% test. Keep both panels together. Save boundaries and dataset hash. No shuffled split. Exclude future information, panel labels that reveal the response, current and other terms used in the output formula, and target-derived irradiance. Fit all preprocessing on training rows. Record allowed predictors, reasons for exclusions and time of availability. Use time-of-day and seasonal features plus independently observed weather. State that same-time weather estimates are retrospective. Restrict evaluation to shared eligible timestamps. Keep final test performance hidden until Day 10.

**Pass** — automated checks confirm no date overlap, no future features and no forbidden predictors. Document seasonal coverage limits of one year.

### Day 7 — Expected output models
Target the cleaned reference panel when its identity is verified. Compare a time-of-day median, time-only regression, the same regression plus weather, and a compact tree model such as HistGradientBoostingRegressor. Use identical samples for comparisons. Report validation MAE, RMSE, R² where defined, sample count, runtime and errors by time of day. Keep the simplest competitive model. Check whether weather actually helps via a matched feature ablation. Use precision appropriate to the measurements.

**Pass** — make train and make validate run on CPU and produce reports/validation.csv, model metadata and a residual plot. Record what failed and why.

## Week 2 | Test alerts and ship the project

### Day 8 — Persistent alerts
For A, flag sustained paired underperformance. For B, flag sustained shortfalls relative to predicted reference output. Start with a fixed percentage benchmark and a threshold calibrated from validation residuals. Compare persistence windows of 30, 60 and 90 minutes. Gate on sufficient reference or predicted output. A gap must interrupt persistence. Group consecutive flags into events and record start, end, duration, method, gap, data coverage and reason. Expose separate states for insufficient data and low expected output. Choose parameters using validation only and freeze them.

**Pass** — isolated spikes, low light, missing intervals, midnight and sustained drops all have explicit tests. The alert text says what to inspect without diagnosing a cause.

### Day 9 — Controlled stress test
Work on a copy. Inject seeded output drops of 10%, 20% and 40% for 30, 60 and 120 minutes into eligible daytime windows. Add a separate missing-data scenario. Ensure label intervals are saved, non-overlapping and independent of model predictions. In A, simulate a comparison panel from the reference trace with controlled noise. In B, perturb reference output only, keeping model inputs independent. Run first on validation. Preserve unchanged controls. Record detection by severity, duration and method. Match alerts to injections one-to-one using time overlap. Report detection delay and unmatched alerts per eligible day. Also report how many alerts already existed on controls.

**Pass** — reproducible event-level scoring tests cover duplicates, late detection, zero events and missed events. Label all injection metrics simulated. Natural events have unknown truth.

### Day 10 — Locked evaluation
Save model, feature set, seed, thresholds and split in a versioned configuration. Run the final chronological holdout once per frozen configuration. Store reports/metrics.json, reports/events_summary.csv and figures. Include denominators and units. Separate observed gaps, expected-output accuracy and simulated detection. Compare with the simplest baseline. Explain any degradation by month or coverage. If the test reveals a bug, disclose the rerun. Avoid tuning to the test set. Optional transfer analysis only after the core checks pass.

**Pass** — a results table traces to command, input hash and configuration. Never promise an accuracy percentage or external validity.

### Day 11 — Dashboard
Build app/streamlit_app.py with Plotly. Use precomputed artefacts. Include Overview, Panel comparison, Alerts and Model evaluation. Offer date range, daily drill-down, panel selection, units, coverage badges, a downloadable event table, source attribution and visible limitations. Use consistent colours, readable labels and mobile-friendly charts. Isolate simulated scenarios behind an explicit toggle with persistent labelling. If data is absent, display setup steps and an opt-in demo.

**Pass** — make app launches locally, filters update figures and CSV together, dates with no records show a helpful message, and no training runs during interaction.

### Day 12 — Tests and continuous integration
Test the whole pipeline using only a tiny generated fixture in CI. Add GitHub Actions on push and pull requests with read-only repository permission, a supported Python version, lint and pytest. Validate dashboard behaviour with Streamlit AppTest. Inspect desktop and narrow layouts. Capture screenshots from the real app, or visibly label demo screenshots. Keep reports compact and accessible.

**Pass** — local CI-equivalent checks and an offline end-to-end smoke run succeed. Capture exact commands and failures.

### Day 13 — Evidence and writing
Write reports/study.md and a polished README covering the question, quick start, screenshot, data licence, methods, one key result, failure cases, limitations and reproduction steps. Create docs/interview.md with five evidence-based questions. Prepare docs/application_evidence.md locally with two CV bullets and a short motivation-letter paragraph referencing actual metrics and paths. Keep personal drafts outside the public repository. Explain how the project relates to distributed generation at Vaasa, sensor networks at IHU and renewable energy in buildings at UPV/EHU. Never describe an offline prototype as deployed. Verify that each claim is supported by a saved run.

**Pass** — another person can trace every quantitative claim and distinguish observed from simulated data. Preserve the original starter instructions as docs/START_HERE.md.

### Day 14 — Reproduce and release
Rebuild from a clean temporary checkout and documented data location. Provide make setup, make test, make lint, make demo, make data, make pipeline and make app. The pipeline reproduces the frozen configuration without tuning. Validate a fresh run against recorded results to a documented tolerance. Check git status, git diff --cached, tracked files, large blobs and history for secrets or private files. Commit only intended source, compact reproducible reports, CI, public documentation and permitted screenshots. Choose a code licence with the owner if needed. Dataset licensing is separate.

For an authorised GitHub push, check git remote -v, gh auth status and gh api user --jq .login. Verify repo identity and visibility. For a new private repo with no origin use:

    gh repo create SolarWatch-BD --private --source=. --remote=origin --push

For an existing matching origin, fetch and check divergence, then use git push -u origin HEAD on the intended branch. Resolve unexpected history or visibility with the owner. Never force-push. Verify the remote branch hash against git rev-parse HEAD, inspect the CI run if available, and return the repository URL, branch and commit. If sign-in is needed, use the local gh auth login flow. Leave remote status pending if unverified.

**Done** — source-backed real results, reproducible pipeline, automated tests, usable dashboard, research report, public README, local application evidence and Git history. Report GitHub delivery separately. List any incomplete checks. A demo-only build is partial.
