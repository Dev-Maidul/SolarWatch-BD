"""Exploratory hourly PVWatts and residual modelling on non-holdout dates."""
import argparse
import hashlib
import json
import tempfile
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd

from solarwatch.alerts import eligible_days, event_table, signals, with_timing
from solarwatch.design import TIME, WEATHER
from solarwatch.models import accuracy
from solarwatch.simulation import inject, labels_for, match_events
from solarwatch.source import download

REGIONAL = ("shortwave_radiation", "temperature_2m", "wind_speed_10m")
UNITS = {"shortwave_radiation": "W/m²", "temperature_2m": "°C", "wind_speed_10m": "m/s"}


def read_weather(path, zone):
    response = json.loads(path.read_text())
    if response["timezone"] != zone or any(response["hourly_units"][k] != v for k, v in UNITS.items()):
        raise ValueError("Unexpected ERA5 weather units or timezone")
    records = response["hourly"]
    ends = pd.DatetimeIndex(records["time"], tz=zone)
    if not ends.is_unique or not ends.is_monotonic_increasing:
        raise ValueError("ERA5 hour ends must be ordered and unique")
    frame = pd.DataFrame({name: records[name] for name in REGIONAL}, index=ends - pd.Timedelta(hours=1))
    frame.loc[frame.shortwave_radiation.lt(0), "shortwave_radiation"] = np.nan
    frame.loc[frame.wind_speed_10m.lt(0), "wind_speed_10m"] = np.nan
    digest = hashlib.sha256(json.dumps(records, separators=(",", ":"), sort_keys=True).encode()).hexdigest()
    return frame, {"hourly_sha256": digest, "grid": [response["latitude"], response["longitude"]],
                   "timezone": zone, "requested_records": len(frame)}


def weather_cache(path, url, zone):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as work:
            partial = Path(work) / "weather.json"
            download(url, partial)
            read_weather(partial, zone)
            partial.replace(path)
    return read_weather(path, zone)


def hourly_inputs(design, weather):
    quarter = design.sort_index()
    bins = quarter.index.floor("h")
    fields = ["coverage", "reference_w", "comparison_w", *TIME, *WEATHER]
    hours = quarter[fields].groupby(bins).mean()
    status = quarter.groupby(bins).agg(quarters=("split", "size"), supported=("eligible", "sum"),
                                       partitions=("split", "nunique"), split=("split", "first"))
    hours = hours.join(status).join(weather)
    hours["eligible"] = (
        hours.quarters.eq(4) & hours.supported.eq(4) & hours.partitions.eq(1)
        & hours[list(REGIONAL)].notna().all(axis=1)
    )
    hours["clock_bin"] = hours.index.hour
    return hours


def pvwatts(frame, settings):
    from pvlib.pvsystem import pvwatts_dc
    from pvlib.temperature import faiman

    ghi = frame.shortwave_radiation
    temp = faiman(ghi, frame.temperature_2m, frame.wind_speed_10m,
                  u0=settings["faiman_u0"], u1=settings["faiman_u1"])
    return pvwatts_dc(ghi, temp, settings["rated_power_w"], settings["gamma_per_c"]).clip(lower=0)


def estimates(train, validation, settings):
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    predictions = pd.DataFrame(index=validation.index)
    clocks = train.groupby("clock_bin").reference_w.median()
    predictions["clock_median"] = validation.clock_bin.map(clocks).fillna(train.reference_w.median())
    legacy = [*TIME, *WEATHER]
    predictors = legacy + [*REGIONAL, "physics_w"]
    for name, fields, is_residual in [
        ("weather_ridge", legacy, False), ("physics_hybrid", predictors, True),
    ]:
        target = train.reference_w - train.physics_w if is_residual else train.reference_w
        model = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                              Ridge(alpha=settings["residual_ridge_alpha"]))
        model.fit(train[fields], target)
        correction = model.predict(validation[fields])
        predictions[name] = correction + validation.physics_w if is_residual else correction
    predictions["pvwatts_horizontal"] = validation.physics_w
    return predictions.clip(lower=0)


def compare(estimate, validation, config, settings):
    q, pair = config["quality"], config["pairing"]
    rng = np.random.default_rng(config["seed"])
    scenario = {"simulation": {
        "drop_fractions": settings["severity"], "duration_minutes": settings["duration_minutes"],
        "repeats": settings["repeats"], "guard_minutes": settings["guard_minutes"],
        "missing_duration_minutes": 60, "missing_episodes": 0,
    }, "quality": q, "pairing": pair}
    labels = labels_for(validation, scenario, rng)
    rows, matches = [], []
    for column in estimate:
        frame = validation.assign(expected_w=estimate[column])
        rule = {"method": "model", "name": "shared_fixed", "threshold": settings["threshold"],
                "persistence_minutes": settings["persistence_minutes"]}
        altered = inject(frame, labels, "model", 1.0, "drop")
        changed = signals(altered, "model", q, pair)
        control = signals(frame, "model", q, pair)
        events = event_table(changed, rule, q, pair)
        outcomes, unmatched = match_events(events, labels)
        days = eligible_days(changed)
        control_days = eligible_days(control)
        detected = int(outcomes.detected.sum())
        controls = len(event_table(control, rule, q, pair))
        rows.append({
            "model": column, "injected": len(outcomes), "detected": detected,
            "detection_rate": detected / len(outcomes),
            "median_delay_minutes": outcomes.delay_minutes.median(),
            "unmatched_alerts": unmatched, "eligible_dates": days,
            "unmatched_alerts_per_date": unmatched / days if days else None,
            "control_alerts": controls, "control_eligible_dates": control_days,
            "control_alerts_per_date": controls / control_days if control_days else None,
        })
        matches.append(outcomes.assign(model=column))
    return pd.DataFrame(rows), labels, pd.concat(matches, ignore_index=True)


def run(processed, output, study, settings, weather_path):
    from pvlib import __version__ as pvlib_version

    physics = settings["physics"]
    weather, provenance = weather_cache(weather_path, physics["weather_url"], study["timezone"])
    quarter = pd.read_parquet(processed / "design.parquet",
                              filters=[("split", "in", ["train", "validation"])])
    raw = pd.read_parquet(processed / "matched.parquet", columns=["timestamp"])
    raw = raw.loc[raw.timestamp.dt.normalize().isin(quarter.index.normalize().unique())]
    hours = with_timing(hourly_inputs(quarter, weather), raw, 60)
    hours["physics_w"] = pvwatts(hours, physics)
    train = hours.loc[hours.split.eq("train") & hours.eligible]
    validation = hours.loc[hours.split.eq("validation")]
    eligible_validation = validation.loc[validation.eligible]
    forecast = estimates(train, eligible_validation, physics)
    accuracy_table = pd.DataFrame([
        {"model": name, **accuracy(eligible_validation.reference_w, forecast[name])} for name in forecast
    ])
    protocol = study | {"pairing": study["pairing"] | {"window_minutes": 60}}
    alerts, labels, matches = compare(forecast, validation, protocol, settings["stress"])
    provenance |= {
        "scope": "EXPLORATORY VALIDATION ONLY",
        "archive_sha256": study["source"]["sha256"], "pvlib": pvlib_version,
        "train_hours": len(train), "validation_eligible_hours": len(eligible_validation),
        "validation_candidate_hours": len(validation),
        "train_first": str(train.index.min()), "train_last": str(train.index.max()),
        "validation_first": str(eligible_validation.index.min()),
        "validation_last": str(eligible_validation.index.max()),
        "seed": study["seed"],
    }
    output.mkdir(parents=True, exist_ok=True)
    accuracy_table.to_csv(output / "accuracy.csv", index=False)
    alerts.assign(evidence="SIMULATED").to_csv(output / "alerts.csv", index=False)
    labels.to_csv(output / "injections.csv", index=False)
    matches.to_csv(output / "injection_matches.csv", index=False)
    (output / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    print(accuracy_table.to_string(index=False))
    print(alerts.to_string(index=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--processed", type=Path, default=Path("data/processed"))
    parser.add_argument("--out", type=Path, default=Path("reports/exploration"))
    parser.add_argument("--weather", type=Path)
    args = parser.parse_args()
    study = tomllib.loads(Path("configs/study.toml").read_text())
    settings = tomllib.loads(Path("configs/exploration.toml").read_text())
    run(args.processed, args.out, study, settings, args.weather or Path(settings["physics"]["weather_file"]))


if __name__ == "__main__":
    main()
