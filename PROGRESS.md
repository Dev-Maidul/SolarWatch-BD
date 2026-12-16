# SolarWatch BD progress

Current state — bootstrap verified. Next task — Day 2. Publication is pending.

| Day | Deliverable | Status | Evidence |
|---|---|---|---|
| 01 | Bootstrap | Complete | Python 3.13.2, locked dependencies, lint and fixture test |
| 02 | Acquire | Pending | |
| 03 | Parse | Pending | |
| 04 | Audit | Pending | |
| 05 | Pair | Pending | |
| 06 | Split | Pending | |
| 07 | Model | Pending | |
| 08 | Alert | Pending | |
| 09 | Simulate | Pending | |
| 10 | Evaluate | Pending | |
| 11 | Dashboard | Pending | |
| 12 | Tests and CI | Pending | |
| 13 | Report | Pending | |
| 14 | Reproduce | Pending | |

## Session log

Append date, day, commands run, tests passed/failed, evidence paths, data or model version, decisions, blocker, next action and Git status. Keep separate states for demo, real-data evaluation and remote delivery. Use git log for commit identifiers.

- 2026-12-16 · Day 1 · Preflight found Apple Silicon, no local data and no parent Git repository. Initialized main with existing author configuration. Python 3.13.2 was available locally. Installed the editable package in .venv and locked dependencies. A premature test during installation lacked pandas. The completed environment passed pip check, Ruff and the DEMO fixture test. Git ignores raw data.
