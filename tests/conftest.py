import pandas as pd
import pytest


@pytest.fixture
def demo_day():
    """DEMO readings with one missing timestamp and one duplicate."""
    times = pd.date_range("2020-01-01 11:30", periods=121, freq="30s")
    reference = 0.9
    frame = pd.DataFrame({"timestamp": times, "reference": reference, "comparison": reference})
    frame.loc[frame.timestamp.dt.hour == 12, "comparison"] *= 0.6
    return pd.concat([frame.drop(index=10), frame.iloc[[20]]], ignore_index=True)
