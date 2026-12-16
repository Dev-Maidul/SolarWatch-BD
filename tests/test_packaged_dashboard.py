import hashlib
import json
from datetime import date
from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_packaged_real_dashboard(monkeypatch):
    bundle = Path("app/precomputed").resolve()
    manifest = json.loads((bundle / "manifest.json").read_text())
    assert manifest["dataset_version"] == "g6pxf8nnt6.1"
    assert manifest["metrics_sha256"] == hashlib.sha256(Path("reports/metrics.json").read_bytes()).hexdigest()
    assert sum(x["bytes"] for x in manifest["files"].values()) < 1024**2
    for name, spec in manifest["files"].items():
        assert hashlib.sha256((bundle / name).read_bytes()).hexdigest() == spec["sha256"]
    monkeypatch.setenv("SOLARWATCH_PROCESSED", str(bundle))
    monkeypatch.delenv("SOLARWATCH_REPORTS", raising=False)
    monkeypatch.delenv("SOLARWATCH_DEMO", raising=False)
    app = AppTest.from_file("app/streamlit_app.py", default_timeout=20).run()
    assert [item.value for item in app.metric] == ["295 / 366", "77%", "2.4%"]
    assert not app.warning
    app.radio[0].set_value("Panel comparison").run()
    assert len(app.get("plotly_chart")) == 2
    app.date_input[0].set_value((date(2019, 11, 5), date(2019, 11, 5))).run()
    assert "No eligible readings" in app.info[0].value
    app.date_input[0].set_value((date(2020, 8, 31), date(2020, 10, 30))).run()
    app.radio[0].set_value("Alerts").run()
    assert len(app.get("download_button")) == 1
    assert app.dataframe[0].value.evidence.eq("OBSERVED").all()
    app.toggle[0].set_value(True).run()
    assert app.dataframe[0].value.status.eq("SIMULATED").all()
    app.radio[0].set_value("Model evaluation").run()
    assert app.dataframe[0].value.n.eq(2806).all()
    assert not app.exception
