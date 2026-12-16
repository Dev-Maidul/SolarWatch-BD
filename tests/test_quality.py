import tomllib
from pathlib import Path

import pandas as pd

from solarwatch.quality import matched_observations, quality_flags


def test_missing_and_zero_are_distinct():
    times = pd.date_range("2020-01-01 12:00", periods=2, freq="30s", tz="Asia/Dhaka")
    frame = pd.DataFrame({
        "timestamp": times.repeat(2), "panel": ["clean", "dusty"] * 2,
        "power_w": [0, 0, None, 1], "short_circuit_a": [0, 0, None, 0.1],
        "duplicate_conflict": False, "filename_date_conflict": False,
    })
    config = tomllib.loads(Path("configs/study.toml").read_text())
    flagged, _, _ = quality_flags(frame, config["quality"])
    assert flagged.missing_power.sum() == 1
    assert flagged.zero_power.sum() == 2
    assert flagged.valid.sum() == 3
    assert matched_observations(flagged).reference_w.tolist() == [0]
