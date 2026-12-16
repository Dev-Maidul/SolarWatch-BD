import solarwatch


def test_demo_day(demo_day):
    assert solarwatch.__doc__
    assert demo_day.timestamp.duplicated().sum() == 1
    assert demo_day.timestamp.nunique() == 120
    assert (demo_day.loc[demo_day.timestamp.dt.hour == 12, "comparison"] < 0.9).all()
