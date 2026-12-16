"""Deterministic synthetic panel profiles for demo screens and offline checks."""
import numpy as np
import pandas as pd


def demo_profile(times, day_index=0):
    minute = times.hour + times.minute / 60 + times.second / 3600
    daylight = np.maximum(0, np.sin((minute - 6) / 12 * np.pi))
    variation = 0.85 + 0.11 * np.cos(day_index * 1.9)
    reference = 14 * daylight**1.5 * variation + 0.03
    drop = (minute >= 11.5) & (minute < 12.5) & (day_index % 3 == 0)
    comparison = reference * (0.96 - 0.34 * drop)
    return reference, comparison


def dashboard_demo():
    timestamp = pd.date_range("2020-07-01", periods=5 * 96, freq="15min", tz="Asia/Dhaka")
    timestamp = timestamp[(timestamp.hour >= 6) & (timestamp.hour < 18)]
    pieces = []
    for i, date in enumerate(timestamp.normalize().unique()):
        times = timestamp[timestamp.normalize() == date]
        reference, comparison = demo_profile(times, i)
        pieces.append(pd.DataFrame({"reference_w": reference, "comparison_w": comparison}, index=times))
    windows = pd.concat(pieces).rename_axis("timestamp")
    windows["coverage"] = 1.0
    windows.loc["2020-07-03 10:00":"2020-07-03 12:00", :] = np.nan
    windows["coverage"] = windows.coverage.fillna(0)
    days = windows.groupby(windows.index.normalize()).agg(
        reference_wh=("reference_w", "sum"), comparison_wh=("comparison_w", "sum"), coverage=("coverage", "mean")
    )
    days[["reference_wh", "comparison_wh"]] *= 0.25
    days["relative_gap"] = ((days.reference_wh - days.comparison_wh) / days.reference_wh).where(days.coverage.ge(0.8))
    return windows, days.rename_axis("date")
