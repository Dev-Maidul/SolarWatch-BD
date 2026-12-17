# SolarWatch BD progress

Current state — All 14 milestones complete locally. Real-data reproduction and offline DEMO verified. The repository is prepared for publication.

| Day | Deliverable | Status | Evidence |
|---|---|---|---|
| 01 | Bootstrap | Complete | Python 3.13.2, locked dependencies, lint and fixture test |
| 02 | Acquire | Complete | reports/data_audit.md, local source manifest and cache |
| 03 | Parse | Complete | docs/data_dictionary.md and data/processed/observations.parquet |
| 04 | Audit | Complete | reports/data_audit.md, quality.json, coverage.png, daily_traces.png |
| 05 | Pair | Complete | reports/paired_summary.json, paired_monthly.csv, paired.png |
| 06 | Split | Complete | reports/split.json and docs/evaluation_design.md |
| 07 | Model | Complete | validation.csv, model_metadata.json, validation_residuals.png |
| 08 | Alert | Complete | alert_rules.json, alert_validation.csv and docs/alerts.md |
| 09 | Simulate | Complete | validation_injection_summary.csv and validation_injection_results.csv |
| 10 | Evaluate | Complete | configs/frozen.json, metrics.json, holdout_accuracy.csv, events_summary.csv |
| 11 | Dashboard | Complete | app/streamlit_app.py, make app and precomputed dashboard artefacts |
| 12 | Tests and CI | Complete locally | checks.yml, test_pipeline_app.py, dashboard screenshots |
| 13 | Report | Complete | README.md, reports/study.md, docs/interview.md, ignored local evidence |
| 14 | Reproduce | Complete locally | docs/reproduce.md, clean-checkout verification of 15 artefacts |

## Session log

Append date, day, commands run, tests passed/failed, evidence paths, data or model version, decisions, blocker, next action and Git status. Keep separate states for demo, real-data evaluation and remote delivery. Use git log for commit identifiers.

- 2026-12-16 · Day 1 · Preflight found Apple Silicon, no local data and no parent Git repository. Initialized main with existing author configuration. Python 3.13.2 was available locally. Installed the editable package in .venv and locked dependencies. A premature test during installation lacked pandas. The completed environment passed pip check, Ruff and the DEMO fixture test. Git ignores raw data.

- 2026-12-16 · Day 2 · Read the Mendeley V1 landing page, manifest endpoint and API documentation. The direct file route returned HTTP 403. Retrieved the publisher's Download All ZIP in byte ranges, verified the nested original against the published SHA-256 and size, inspected three CSVs and counted 295. Re-ran make data from cache. Ruff and five tests passed, including cache reuse, corrupt input and unsafe paths.

- 2026-12-16 · Day 3 · make ingest normalized 408,059 wide rows. One missing date was rejected. 17 member-specific ISO month/day inversions were repaired and flagged using member names, preserving the original dates. The naive ISO interpretation had created spurious dates and false overlaps. After repair, 816,116 panel rows became 816,034 after 82 conflict duplicates were removed and sidecarred. The published formula and implied median fill factor of 0.65 support calculated W as the analysis target. Ruff and eight tests passed. Wind units remain undocumented.

- 2026-12-16 · Day 4 · make audit found 295 recorded local dates and 71 missing dates; 405,662 shared valid timestamps after conflicting and off-hours exclusions. Inspected both figures. Added a distinct zero-versus-missing test. Ruff and nine tests passed. Matplotlib emitted dependency deprecations when imported by tests; plotting imports now occur only during rendering.

- 2026-12-16 · Day 5 · make pair ran after fixing timezone-aware pandas array broadcasting found by the irregular-grid test. Hand-checked the irregular trapezoids and zero-reference handling. Ruff and 11 tests passed. Inspected paired.png and the monthly table. Median signed gap was 2.4% over 273 eligible days, with 55 negative days. Sensitivity to removing repaired dates was 2.3% over 258 dates.

- 2026-12-16 · Day 6 · make split froze the date ranges and source hash with 177/59/59 observed dates and 7,942/2,682/2,806 shared eligible windows. The 15-minute weather aggregates use same-window measurements and carry their latest sample time. Feature policy rejects future, target and panel-derived columns. Validation and holdout target performance were unused. Ruff and 17 tests passed.

- 2026-12-16 · Day 7 · make train and make validate ran on CPU. On 2,682 identical validation windows, MAE was 2.76 W for clock median, 2.70 W for time-only ridge, 2.27 W for weather ridge and 1.73 W for weather histogram boosting. With weather, the matched ridge MAE fell 0.43 W (15.9%). The hypothesis that a simple clock or linear model would be competitive within 0.05 W failed on validation. Retained the tree model, with test accuracy unused. Ruff and 17 tests passed.

- 2026-12-16 · Day 8 · make alerts tested 30/60/90-minute persistence on validation only. The fixed 20% model rule produced 26 observed events over 59 days even at 90 minutes and missed the validation alert budget. Its calibrated threshold was 51.5%, compared with 9.1% for the paired method. Stored both benchmarks. Tests asserted that spikes, low output, missing data, cross-window gaps and midnight interrupt events. Ruff and 19 tests passed.

- 2026-12-16 · Day 9 · make simulate ran seeded validation injections: 72 drops in each method and eight separate gaps. The two paired rules confirmed 36 and 35 drops; the fixed and calibrated model rules confirmed five and zero. Unchanged model controls already had 26 and ten events. All missing episodes were marked insufficient. Ruff and 21 tests passed, covering duplicates, late, missed and empty event sets and preservation of unmodified predictors. Rules were retained for the final test.

- 2026-12-16 · Day 10 · Committed the freeze before running make evaluate. On the locked 2,806-window holdout, MAE was 2.98 W clock median, 3.01 W time ridge, 2.47 W weather ridge and 2.51 W selected weather tree. The tree underperformed the clock baseline in October. Paired fixed/calibrated methods confirmed 36/35 of 72 simulated drops, while model fixed/calibrated confirmed 3/1. All eight simulated missing episodes were marked insufficient per rule. Reviewed grouped accuracy, observed-vs-simulated event counts and holdout.png. Ruff and 21 tests passed. One frozen holdout run.

- 2026-12-16 · Day 11 · make app returned a healthy Streamlit endpoint on loopback. Streamlit AppTest exercised overview, daily comparison, an absent local date, filtered holdout alerts and its CSV download, the SIMULATED toggle and model evaluation. Verified healthy rendering from precomputed artefacts, with no fitting or network access during interaction. Ruff and 21 tests passed.

- 2026-12-16 · Day 12 · Added GitHub Actions for Python 3.13 and read-only repository access. The first offline smoke test found a pandas Index used as an array and failed at cumsum. Changed demo profiles to return NumPy arrays. make lint test and make demo then succeeded (23 tests). AppTest compared the filtered table with the actual downloaded CSV and exercised missing-data onboarding. The pinned Matplotlib stack emitted 14 Pyparsing deprecation warnings in the smoke test. Captured real data on Chrome at 1440 px and 390 px wide; chart widths were 960 and 358 px with no page-level overflow. Hosted CI remains pending publication.

- 2026-12-16 · Day 13 · Replaced the starter README while keeping a separate beginner guide in docs/START_HERE.md. Wrote the research report and five evidence-based interview responses. Checked local links and headline values against quality, paired, holdout and simulation artefacts. Verified school connections against official Vaasa, IHU and UPV/EHU course pages. Wrote the two CV bullets and motivation paragraph to ignored docs/application_evidence.md. Ruff and 23 tests passed. Linux CPython 3.13 wheels resolved for the lock; the hosted workflow remains unrun.

- 2026-12-16 · Day 14 · Cloned the local main branch into a clean temporary checkout, imported the immutable publisher ZIP and created a fresh Python 3.13.2 environment. Ran make setup, lint, test, data, demo, pipeline and verify. Ruff, 23 tests and pip check passed, with 14 Matplotlib dependency deprecation warnings. All 15 numeric evidence artefacts reproduced within absolute and relative tolerance 1e-9. AppTest opened the reproduced real dashboard and confirmed 2,806 holdout windows. An independent make data run from an empty cache downloaded and verified the publisher ZIP and reused it without modifying the file. Confirmed make evaluate refuses to replace the first locked output without changing its checksum. Reviewed staged changes, all tracked paths, historical blobs, and common secret-signature patterns. Raw data, models, generated outputs and personal evidence are ignored. No GitHub remote is configured. Code licence selection remains pending. Next command for local use: make app.

## Enhancement milestones

- Enhancement 1 · Complete · Verified V1 inputs and evaluated pvlib and a train-only residual Ridge with independent ERA5 reanalysis. The comparison covers 660 previously explored validation hours. Retained the frozen configuration and original holdout artefacts. The hybrid improved MAE and increased unmatched alert burden relative to local weather Ridge. Commands and evidence are in reports/exploration/physics.md.
- Enhancement 2 · Audit complete, transfer blocked · make external verified the file-level publisher digest. The 2,880-row release contains half-hour data, despite a nominal 30-second catalogue description, and one tracking P versus V×I discrepancy. The target and panel information prevent defensible comparable transfer metrics. Ruff and 25 tests passed. See reports/external/transfer.md.
- 2026-12-17 · Enhancement 3 · Deployment bundle verified locally. Exported 532,604 bytes of attributed primary-data tables. A clean runtime-only Python 3.13 installation passed pip check and exercised all four dashboard sections and the simulation toggle without installing the project package or model training dependencies. Ruff and 26 tests passed. Built and visually checked the four-page research PDF. The original frozen protocol, holdout and core lock remain intact. Updated private application evidence. Streamlit authorization and public URL verification are tracked separately.
- 2026-12-17 · Public deployment · Deployed main to [SolarWatch BD](https://solarwatch-bd.streamlit.app/) on Streamlit Community Cloud with Python 3.13. A signed-out browser verified Overview, Panel comparison, Alerts, the observed CSV download, the simulation label and Model evaluation. The app also resumed after the Community Cloud wake prompt. Added the public link to the README and deployment guide.
