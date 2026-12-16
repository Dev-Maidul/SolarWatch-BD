import json

import pandas as pd

from solarwatch.design import TIME, WEATHER
from solarwatch.physics import REGIONAL, UNITS, hourly_inputs, read_weather


def test_irradiance_previous_hour_and_complete_coverage(tmp_path):
    path = tmp_path / "weather.json"
    path.write_text(json.dumps({
        "timezone": "Asia/Dhaka", "latitude": 23.75, "longitude": 90.25, "hourly_units": UNITS,
        "hourly": {"time": ["2020-01-01T07:00", "2020-01-01T08:00"],
                   **{name: [100, 200] for name in REGIONAL}},
    }))
    weather, _ = read_weather(path, "Asia/Dhaka")
    t = pd.date_range("2020-01-01 06:00", periods=7, freq="15min", tz="Asia/Dhaka")
    quarter = pd.DataFrame({
        **dict.fromkeys([*TIME, *WEATHER], 0.0),
        "coverage": 1.0, "reference_w": 3.0, "comparison_w": 2.0,
        "eligible": True, "split": "validation",
    }, index=t)
    result = hourly_inputs(quarter, weather)
    assert result.shortwave_radiation.tolist() == [100, 200]
    assert result.eligible.tolist() == [True, False]
