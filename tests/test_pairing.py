import pandas as pd
import pytest

from solarwatch.pairing import daily_energy, daylight_grid, relative_gap


def test_gap_keeps_negatives_and_rejects_zero_denominator():
    gap = relative_gap(pd.Series([0, 0.4, 2, 4]), pd.Series([1, 1, 3, 2]), 0.5)
    assert gap.iloc[:2].isna().all()
    assert gap.iloc[2:].tolist() == [-0.5, 0.5]


def test_irregular_matched_wh_without_gap_or_overnight_bridge():
    t = pd.DatetimeIndex([
        "2020-01-01 06:00:00", "2020-01-01 06:00:30", "2020-01-01 06:01:30",
        "2020-01-01 06:05:00", "2020-01-02 06:00:00",
    ], tz="Asia/Dhaka")
    readings = pd.DataFrame({"timestamp": t, "reference_w": [0, 2, 4, 10, 10],
                             "comparison_w": [0, 1, 2, 10, 10]})
    coverage = pd.Series(1.0, index=t.normalize().unique())
    q = {"max_gap_seconds": 75, "start_hour": 6, "end_hour": 7, "minimum_coverage": 0.01}
    daily = daily_energy(readings, coverage, q, {"min_reference_w": 0.5})
    assert daily.reference_wh.iloc[0] == pytest.approx((30 * 1 + 60 * 3) / 3600)
    assert daily.relative_gap.iloc[0] == pytest.approx(0.5)
    assert daily.reference_wh.iloc[1:].isna().all()
    assert len(daylight_grid(coverage.index, q, 15)) == 8
