import tomllib
from pathlib import Path

import pandas as pd
import pytest

from solarwatch.design import WEATHER, date_split, design_frame, feature_lists

CONFIG = tomllib.loads(Path("configs/study.toml").read_text())


def test_chronological_splits_keep_whole_dhaka_dates():
    dates = pd.date_range("2020-01-01", periods=10, tz="Asia/Dhaka")
    result = date_split(dates.repeat(2)[::-1], CONFIG["evaluation"])
    train, val, holdout = result.values()
    assert [len(train), len(val), len(holdout)] == [6, 2, 2]
    assert train.max() < val.min() < val.max() < holdout.min()


@pytest.mark.parametrize("forbidden", ["reference_w", "short_circuit_a", "next_hour_weather", "panel"])
def test_feature_policy(forbidden):
    cfg = CONFIG["evaluation"] | {"weather_features": [forbidden]}
    with pytest.raises(ValueError, match="feature policy|Feature policy"):
        feature_lists(cfg)


def test_weather_is_aggregated_within_each_window_only():
    t = pd.date_range("2020-01-01 06:00", periods=3, freq="15min", tz="Asia/Dhaka")
    matched = pd.DataFrame({"timestamp": t + pd.Timedelta(minutes=14), **{
        name: [1, 2, 3] for name in WEATHER
    }})
    windows = pd.DataFrame({"coverage": 1.0, "reference_w": 1.0, "comparison_w": 0.8}, index=t)
    dates = pd.date_range("2020-01-01", periods=10, tz="Asia/Dhaka")
    result = design_frame(matched, windows, dates, CONFIG)
    assert result.humidity_pct.tolist() == [1, 2, 3]
    assert (result.weather_last_sample < result.index + pd.Timedelta(minutes=15)).all()
