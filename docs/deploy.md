# Deploy the read-only dashboard

[Live SolarWatch BD dashboard](https://solarwatch-bd.streamlit.app/)

Streamlit Community Cloud uses the GitHub repository `Dev-Maidul/SolarWatch-BD`, branch `main`, path `app/streamlit_app.py`, and **Python 3.13**. Use the repository owner's Streamlit account and connected GitHub account. In the Community Cloud workspace, choose **Create app**, **Deploy a public app from GitHub**, set the values above and select Python 3.13 in **Advanced settings**. The app requires no secrets. [Community Cloud deployment instructions](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy).

The root `requirements.txt` installs the application dependencies with the original environment lock as constraints. The entry point resolves paths from its source file and uses the checked-in CC BY 4.0 derived snapshot when local reproduction artefacts are absent. The app imports no training dependencies during the real-data flow. It renders Overview, Panel comparison, Alerts, Model evaluation and explicitly toggled simulated results from precomputed tables.

## Local runtime check

In a checkout containing the committed dashboard files, install the cloud dependencies and start Streamlit:

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app/streamlit_app.py
```

To export the frozen snapshot again, run `make dashboard-data` from the milestone checkout after producing its `data/processed` artefacts. For a standard reproduced run use `.venv/bin/python scripts/export_dashboard.py --processed artifacts/real/processed --reports artifacts/real/reports`. The export excludes raw observations, fitted model files and source-row provenance. [Source licence and transformations](../app/precomputed/ATTRIBUTION.md).

The public deployment was verified in a signed-out browser across all four sections, including a successful Alerts CSV download. Streamlit may sleep after inactivity. Use the on-page wake button if requested, then allow the app to start. The expected Overview numbers are 295 / 366 observed dates, 77% mean shared coverage and 2.4% median daily gap. Enable the explicit simulation toggle to confirm the alert status. Check that the model evaluation reports 2,806 holdout windows.
