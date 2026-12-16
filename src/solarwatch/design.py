"""Create chronological groups and same-window features for retrospective estimation."""
import argparse
import json
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd

TIME = ("day_sin", "day_cos", "day_sin2", "day_cos2", "season_sin", "season_cos")
WEATHER = ("wind_speed_source", "humidity_pct", "pressure_hpa")
PARTITIONS = ("train", "validation", "test")


def date_split(timestamps, cfg):
    dates = pd.DatetimeIndex(timestamps).normalize().unique().sort_values()
    count = len(dates)
    n_train = int(count * cfg["train_fraction"])
    n_validation = int(count * cfg["validation_fraction"])
    boundaries = (0, n_train, n_train + n_validation, count)
    if not 0 < n_train < n_train + n_validation < count:
        raise ValueError("Each chronological split needs at least one date")
    return {
        name: dates[start:end]
        for name, start, end in zip(PARTITIONS, boundaries[:-1], boundaries[1:], strict=True)
    }


def feature_lists(cfg):
    time = tuple(cfg["time_features"])
    weather = tuple(cfg["weather_features"])
    for requested, supported in [(time, TIME), (weather, WEATHER)]:
        if set(requested) - set(supported) or len(set(requested)) != len(requested):
            raise ValueError("Feature policy forbids unknown, future and target-derived columns")
    return time, weather


def design_frame(matched, windows, dates, config):
    q, cfg = config["quality"], config["evaluation"]
    feature_lists(cfg)
    width = config["pairing"]["window_minutes"]
    raw_weather = matched.loc[:, list(WEATHER)].copy()
    raw_weather["wind_speed_source"] = raw_weather.wind_speed_source.where(raw_weather.wind_speed_source.ge(0))
    raw_weather["humidity_pct"] = raw_weather.humidity_pct.where(raw_weather.humidity_pct.between(0, 100))
    raw_weather["pressure_hpa"] = raw_weather.pressure_hpa.where(raw_weather.pressure_hpa.between(850, 1100))
    window_start = matched.timestamp.dt.floor(f"{width}min")
    data = windows[["coverage", "reference_w", "comparison_w"]].join(raw_weather.groupby(window_start).mean())
    data["weather_last_sample"] = matched.timestamp.groupby(window_start).max()
    if not (data.weather_last_sample.dropna() < data.weather_last_sample.dropna().index
            + pd.Timedelta(minutes=width)).all():
        raise ValueError("Weather inputs must belong to the current feature window")
    data["eligible"] = data.coverage.ge(q["minimum_coverage"]) & data.reference_w.notna()
    time = data.index + pd.Timedelta(minutes=width / 2)
    minute = time.hour * 60 + time.minute + time.second / 60
    day_phase = 2 * np.pi * minute / 1440
    season_phase = 2 * np.pi * (time.dayofyear - 1) / np.where(time.is_leap_year, 366, 365)
    data["clock_bin"] = data.index.hour * 60 + data.index.minute
    data["day_sin"], data["day_cos"] = np.sin(day_phase), np.cos(day_phase)
    data["day_sin2"], data["day_cos2"] = np.sin(2 * day_phase), np.cos(2 * day_phase)
    data["season_sin"], data["season_cos"] = np.sin(season_phase), np.cos(season_phase)
    data["split"] = "unrecorded"
    for name, group in date_split(dates, cfg).items():
        data.loc[data.index.normalize().isin(group), "split"] = name
    return data


def design(processed, reports, config):
    matched = pd.read_parquet(processed / "matched.parquet", columns=["timestamp", *WEATHER])
    observed = pd.read_parquet(processed / "observations.parquet", columns=["timestamp"])
    windows = pd.read_parquet(processed / "paired_windows.parquet")
    data = design_frame(matched, windows, observed.timestamp, config)
    partitions = date_split(observed.timestamp, config["evaluation"])
    time, weather = feature_lists(config["evaluation"])
    summary = {
        "dataset_version": config["dataset_version"],
        "input_sha256": config["source"]["sha256"],
        "seed": config["seed"],
        "timezone": config["timezone"],
        "target": "reference_w",
        "time_features": list(time),
        "weather_features": list(weather),
        "partitions": {
            name: {
                "first": group[0].strftime("%Y-%m-%d"), "last": group[-1].strftime("%Y-%m-%d"),
                "observed_dates": len(group),
                "eligible_windows": int(data.loc[data.split.eq(name), "eligible"].sum()),
                "weather_missing_eligible_windows": data.loc[
                    data.split.eq(name) & data.eligible, list(weather)
                ].isna().sum().to_dict(),
            }
            for name, group in partitions.items()
        },
    }
    data.to_parquet(processed / "design.parquet")
    (reports / "split.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--processed", type=Path, default=Path("data/processed"))
    parser.add_argument("--reports", type=Path, default=Path("reports"))
    args = parser.parse_args()
    config = tomllib.loads(Path("configs/study.toml").read_text())
    print(json.dumps(design(args.processed, args.reports, config), indent=2))


if __name__ == "__main__":
    main()
