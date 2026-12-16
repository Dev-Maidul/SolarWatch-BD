import pandas as pd

from solarwatch.simulation import inject, match_events


def test_event_matching_credits_one_alert_and_preserves_late_and_missed():
    t = pd.Timestamp("2020-01-01 10:00", tz="Asia/Dhaka")
    hour = pd.Timedelta(hours=1)
    labels = pd.DataFrame({"start": [t, t + 2 * hour, t + 4 * hour],
                           "end": [t + hour, t + 3 * hour, t + 5 * hour]})
    alerts = pd.DataFrame({"start": [t, t, t + 2 * hour], "end": [t + hour, t + hour, t + 4 * hour],
                           "detected_at": [t + hour / 2, t + hour / 2, t + 3.5 * hour]})
    scored, extra = match_events(alerts, labels)
    assert scored.detected.tolist() == [True, False, False]
    assert scored.uncredited_late_overlap.tolist() == [False, True, False]
    assert scored.delay_minutes.iloc[0] == 30
    assert extra == 2
    empty, extra = match_events(alerts.iloc[:0], labels.iloc[:0])
    assert empty.empty
    assert extra == 0
    missed, extra = match_events(alerts.iloc[:0], labels)
    assert not missed.detected.any()
    assert extra == 0


def test_injected_reference_leaves_features_and_source_unchanged():
    times = pd.date_range("2020-01-01 10:00", periods=3, freq="15min", tz="Asia/Dhaka")
    frame = pd.DataFrame({"reference_w": 10.0, "expected_w": 10.0, "humidity_pct": 90.0}, index=times)
    labels = pd.DataFrame({"scenario": ["drop"], "start": [times[0]], "end": [times[2]], "severity": [0.2]})
    altered = inject(frame, labels, "model", 1.0, "drop")
    assert altered.reference_w.tolist() == [8, 8, 10]
    assert altered.expected_w.equals(frame.expected_w)
    assert altered.humidity_pct.equals(frame.humidity_pct)
    assert frame.reference_w.tolist() == [10, 10, 10]
