import tomllib
from pathlib import Path

import pandas as pd

from solarwatch.alerts import event_table, signals

CONFIG = tomllib.loads(Path("configs/study.toml").read_text())
Q, PAIR = CONFIG["quality"], CONFIG["pairing"]
RULE = {"method": "paired", "name": "fixed", "threshold": 0.2, "persistence_minutes": 30}


def frame(timestamps, actual):
    index = pd.DatetimeIndex(timestamps, tz="Asia/Dhaka")
    return pd.DataFrame({
        "reference_w": 2.0, "comparison_w": actual, "eligible": True,
        "first_sample": index, "last_sample": index + pd.Timedelta(minutes=14, seconds=30),
        "internal_gap_seconds": 30, "coverage": 1.0,
    }, index=index)


def test_spike_missing_low_light_and_sustained_gap():
    values = frame(pd.date_range("2020-01-01 10:00", periods=8, freq="15min"),
                   [1.0, 2.0, 1.0, 1.0, 0.1, 1.0, 1.0, 1.0])
    values.iloc[3, values.columns.get_loc("eligible")] = False
    values.iloc[4, values.columns.get_loc("reference_w")] = 0.2
    result = signals(values, "paired", Q, PAIR)
    assert result.state.iloc[3:5].tolist() == ["insufficient_data", "low_expected_output"]
    events = event_table(result, RULE, Q, PAIR)
    assert events.duration_minutes.tolist() == [45]
    assert events.detected_at.iloc[0] == values.index[7]


def test_midnight_and_gap_interrupt_persistence():
    values = frame(["2020-01-01 23:45", "2020-01-02 00:00", "2020-01-02 00:15",
                    "2020-01-02 00:45", "2020-01-02 01:00"], 1.0)
    values.iloc[2, values.columns.get_loc("internal_gap_seconds")] = 120
    values.iloc[4, values.columns.get_loc("first_sample")] += pd.Timedelta(minutes=2)
    assert event_table(signals(values, "paired", Q, PAIR), RULE, Q, PAIR).empty
