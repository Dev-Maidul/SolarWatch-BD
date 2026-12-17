# SolarWatch BD

[Open the live dashboard](https://solarwatch-bd.streamlit.app/)

SolarWatch BD is a reproducible, CPU-only study of two 20 W photovoltaic panels on one Dhaka rooftop. It asks when the comparison panel persistently falls below its paired reference and how much measured weather improves a retrospective estimate of the reference panel's output.

- **Observed pairing.** The median signed daily gap was **2.4% across 273 eligible dates**, with 55 dates favoring the comparison panel. Daily energy was integrated from the publisher's calculated maximum power. [Paired evidence](reports/paired_summary.json)
- **Expected output.** Adding measured weather reduced the matched Ridge holdout MAE from **3.01 W to 2.47 W** on 2,806 windows. The validation-selected tree scored **2.51 W**, versus **2.98 W** for the clock median, and fell behind the clock baseline in October. [Holdout accuracy](reports/holdout_accuracy.csv)
- **Simulated detection.** The fixed paired rule confirmed **36/72** injected drops on time. The fixed model rule confirmed **3/72**, with 38 alerts already present on unchanged model controls. Real inspection candidates have unknown ground truth. [Simulated holdout results](reports/test_injection_summary.csv)

![SolarWatch BD desktop dashboard showing shared daylight coverage from the real Dhaka rooftop data.](reports/dashboard.png)

## Enhancements

- Independent regional ERA5 irradiance supported an hourly PVWatts comparison. The residual hybrid reached **1.73 W MAE**, versus **2.09 W** for horizontal PVWatts and **1.99 W** for local-weather Ridge over 660 previously explored validation hours. The hybrid raised more unmatched alerts than local-weather Ridge. [Exploratory results](reports/exploration/physics.md)
- The external Dhaka archive contained 2,880 half-hour readings. Target, cadence and panel metadata differences blocked a defensible cross-dataset score. [External audit](reports/external/transfer.md)
- The read-only dashboard includes a compact attributed snapshot. [Community Cloud instructions](docs/deploy.md) · [PDF research report](output/pdf/solarwatch-bd-research-report.pdf)

## Quick start

Use Python 3.13 and Make. The lock was tested with Python 3.13.2 on Apple Silicon.

```sh
make setup PYTHON=python3.13
make lint test
make pipeline
make app
```

Open the local address printed by Streamlit, normally `http://127.0.0.1:8501`. The dashboard can read local results from `artifacts/real/` or use its packaged real-data snapshot. Filters support local dates, daily panel traces and downloadable inspection events. Simulated holdout results require an explicit toggle.

The pipeline downloads the public V1 archive, verifies the publisher's SHA-256 and caches the original under `data/raw/primary/`. If the host challenges automated downloads, open the [V1 landing page](https://data.mendeley.com/datasets/g6pxf8nnt6/1), choose **Download All** and save the ZIP inside `data/raw/primary/`. Pass the exact saved filename. Both the Download All wrapper and the exact original inner ZIP are accepted.

```sh
make pipeline ARCHIVE="data/raw/primary/SolarWatch-V1-download.zip"
```

To run the independently labelled synthetic fixture without the rooftop data:

```sh
make demo
SOLARWATCH_PROCESSED=artifacts/demo/processed SOLARWATCH_REPORTS=artifacts/demo/reports make app
```

Use a new output location for another run, for example `make pipeline RUN_DIR=artifacts/reproduction` or `make demo DEMO_DIR=artifacts/demo-replay`. The evaluation protects an existing holdout. Use `make verify` to compare a fresh run with the tracked results. [Reproduction guide](docs/reproduce.md) · [Developer plan](PLAN.md) · [Getting started](docs/START_HERE.md) · [Audit trail](PROGRESS.md).

## Data and methods

Sumaiya Akter, Mehedi Hasan Shawon and Biplob Sarker (2025). *A comprehensive dataset for monitoring photovoltaic panels and weather parameters in urban Bangladesh*. Mendeley Data, V1. [Dataset DOI](https://doi.org/10.17632/g6pxf8nnt6.1) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

The project normalizes 295 wide CSVs to timestamp-panel records in Asia/Dhaka, preserves source-row provenance, identifies duplicate conflicts and flags 17 member-specific date repairs. It matches valid daylight timestamps, computes 15-minute gaps and integrates daily energy over shared intervals of at most 75 seconds. A chronological 177/59/59-date split and an explicit feature allowlist protect the model comparison. Leave current, surface temperature and calculated electrical or irradiance fields out of training. The weather estimates are retrospective. [Data dictionary](docs/data_dictionary.md) · [Quality audit](reports/data_audit.md) · [Frozen protocol](configs/frozen.json).

The evidence covers one rooftop, one pair of panels and one annual cycle. Power was calculated, maintenance event labels were unavailable, and no inverter output or site inspections were available. Model error varies by month. Alerts are candidates for inspection, and the stress test uses idealized steps. The code license is pending the owner's selection. The dataset license is listed separately above.

[Research report](reports/study.md) · [Interview notes](docs/interview.md) · [Narrow dashboard screenshot](reports/dashboard_narrow.png).
