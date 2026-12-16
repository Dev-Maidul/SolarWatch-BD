# Start here

SolarWatch BD is a local research project about two photovoltaic panels on one Dhaka rooftop. Use the synthetic demo to explore the application, or download the archived rooftop observations to reproduce the study.

## Try the demo

```sh
make setup PYTHON=python3.13
make demo
SOLARWATCH_PROCESSED=artifacts/demo/processed SOLARWATCH_REPORTS=artifacts/demo/reports make app
```

Open the local address printed by Streamlit. The demo is visibly labelled and uses generated sensor profiles.

## Reproduce the study

Run `make pipeline` after setup to download and verify the public V1 archive. If the automatic download is unavailable, select **Download All** on the [publisher's V1 page](https://data.mendeley.com/datasets/g6pxf8nnt6/1) and follow the manual archive instructions in the [README](../README.md). Use `make verify` to compare a fresh run with the recorded results.

Start reading with the [research report](../reports/study.md) and [data dictionary](data_dictionary.md). The [implementation plan](../PLAN.md), [progress log](../PROGRESS.md) and [reproduction guide](reproduce.md) document the development and verification steps.
