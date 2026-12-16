import io
import json
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st
from streamlit.testing.v1 import AppTest

from solarwatch.pipeline import pipeline

APP = "app/streamlit_app.py"


def test_offline_end_to_end_and_dashboard(tmp_path, monkeypatch):
    out = tmp_path / "demo"
    metrics_path = pipeline(
        out, Path("configs/study.toml"), Path("configs/frozen.json"), tmp_path / "unused", demo=True
    )
    metrics = json.loads(metrics_path.read_text())
    assert metrics["source_version"] == "DEMO"
    assert metrics["expected_output_accuracy"]["models"][0]["n"] > 0
    assert (out / "DEMO.txt").exists()
    assert not (tmp_path / "unused").exists()
    assert pd.read_parquet(out / "processed/dashboard_windows.parquet").index.is_unique
    monkeypatch.setenv("SOLARWATCH_PROCESSED", str(out / "processed"))
    monkeypatch.setenv("SOLARWATCH_REPORTS", str(out / "reports"))
    captured = []
    download = st.download_button

    def capture_download(label, data, **kwargs):
        captured.append(data)
        return download(label, data, **kwargs)

    monkeypatch.setattr(st, "download_button", capture_download)
    app = AppTest.from_file(APP, default_timeout=20).run()
    assert not app.exception
    assert any("DEMO" in item.value for item in app.warning)
    app.date_input[0].set_value((date(2020, 7, 5), date(2020, 7, 5))).run()
    app.radio[0].set_value("Panel comparison").run()
    assert any("No eligible readings" in item.value for item in app.info)
    app.multiselect[0].set_value([]).run()
    assert any("Select a panel" in item.value for item in app.info)

    app.date_input[0].set_value((date(2020, 7, 1), date(2020, 7, 16))).run()
    app.radio[0].set_value("Alerts").run()
    app.toggle[0].set_value(True).run()
    assert not app.exception
    assert any("SIMULATED" in item.value for item in app.warning)
    assert len(app.get("download_button")) == 1
    shown = app.dataframe[0].value
    downloaded = pd.read_csv(io.StringIO(captured[-1]))
    assert shown.scenario.eq("drop").all()
    assert shown.start.tolist() == downloaded.start.tolist()
    assert shown.method.tolist() == downloaded.method.tolist()
    app.radio[0].set_value("Model evaluation").run()
    assert not app.exception
    assert len(app.dataframe) == 1


def test_missing_data_offers_opt_in_demo(tmp_path, monkeypatch):
    monkeypatch.setenv("SOLARWATCH_PROCESSED", str(tmp_path))
    app = AppTest.from_file(APP, default_timeout=20).run()
    assert not app.metric
    assert "make pipeline" in app.info[0].value
    app.checkbox[0].set_value(True).run()
    assert app.metric
    assert not app.exception
    assert any("DEMO" in item.value for item in app.warning)
