"""Acquire the external Dhaka CSV and audit whether transfer scoring is supportable."""
import argparse
import hashlib
import json
import os
import tempfile
import tomllib
from pathlib import Path, PurePosixPath
from zipfile import ZipFile, is_zipfile

import numpy as np
import pandas as pd

from solarwatch.source import download, members

COLUMNS = [
    "Timestamp", "Date", "Time", "Irradiance(W/m²)", "Temperature(°C)",
    "Voltage_Fixed(V)", "Current_Fixed(A)", "Power_Fixed(W)",
    "Voltage_Tracking(V)", "Current_Tracking(A)", "Power_Tracking(W)",
]


def checked_bytes(path, config):
    if is_zipfile(path):
        with ZipFile(path) as z:
            candidate = [x for x in members(z) if PurePosixPath(x.filename).name == config["filename"]]
            if len(candidate) != 1 or candidate[0].file_size != config["bytes"]:
                raise ValueError("Publisher CSV member is missing or has the wrong size")
            data = z.read(candidate[0])
    else:
        if path.stat().st_size != config["bytes"]:
            raise ValueError("Publisher CSV size mismatch")
        data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != config["sha256"]:
        raise ValueError("Publisher CSV SHA-256 mismatch")
    return data


def acquire(raw, config, supplied=None):
    raw.mkdir(parents=True, exist_ok=True)
    destination = raw / config["filename"]
    if destination.exists():
        checked_bytes(destination, config)
        return destination
    with tempfile.TemporaryDirectory(dir=raw) as work:
        temp = Path(work)
        source = supplied or (temp / "download.zip")
        if supplied is None:
            download(config["url"], source)
        original = temp / "original.csv"
        original.write_bytes(checked_bytes(source, config))
        try:
            os.link(original, destination)
        except FileExistsError:
            checked_bytes(destination, config)
    return destination


def audit(path, config, zone):
    data = pd.read_csv(path, encoding="utf-8-sig")
    if data.columns.tolist() != COLUMNS:
        raise ValueError("Unexpected external CSV schema")
    times = pd.to_datetime(data.Timestamp, format="%Y-%m-%d %H:%M:%S", errors="raise").dt.tz_localize(zone)
    time_conflicts = data.Timestamp.ne(data.Date + " " + data.Time).sum()
    ordered = times.sort_values()
    day = times.dt.normalize()
    by_day = times.groupby(day).size()
    internal = times.groupby(day).diff().dt.total_seconds().dropna()
    power = {}
    anomalies = []
    for panel in ("Fixed", "Tracking"):
        reported = data[f"Power_{panel}(W)"]
        product = data[f"Voltage_{panel}(V)"] * data[f"Current_{panel}(A)"]
        residual = reported - product
        inconsistent = residual.abs().gt(0.02)
        power[panel.lower()] = {
            "power_w_min": float(reported.min()),
            "power_w_max": float(reported.max()),
            "product_discrepancies_over_0_02_w": int(inconsistent.sum()),
            "voltage_at_12_v": int(data[f"Voltage_{panel}(V)"].eq(12).sum()),
        }
        for i in data.index[inconsistent]:
            anomalies.append({"timestamp": times[i].isoformat(), "panel": panel.lower(),
                              "reported_w": float(reported[i]), "voltage_times_current_w": float(product[i]),
                              "residual_w": float(residual[i])})
    scope = {
        "dataset_version": config["dataset_version"], "sha256": config["sha256"],
        "publisher_url": config["url"], "bytes": config["bytes"], "columns": COLUMNS,
        "rows": len(data), "local_time_assumption": zone,
        "first": ordered.iloc[0].isoformat(), "last": ordered.iloc[-1].isoformat(),
        "observed_dates": len(by_day), "within_date_intervals": {
            str(int(k)): int(v) for k, v in internal.value_counts().sort_index().items()
        },
        "days_by_row_count": {str(k): int(v) for k, v in by_day.value_counts().items()},
        "duplicate_times": int(times.duplicated().sum()),
        "timestamp_field_conflicts": int(time_conflicts),
        "nonfinite_cells": int((~np.isfinite(data[COLUMNS[3:]])).sum().sum()),
        "irradiance_range_w_m2": data[COLUMNS[3]].agg(["min", "max"]).to_dict(),
        "temperature_range_c": data[COLUMNS[4]].agg(["min", "max"]).to_dict(),
        "power": power, "arithmetic_anomalies": anomalies,
        "transfer": {
            "status": "BLOCKED_INCOMPATIBLE_MEASUREMENTS",
            "reasons": [
                "The external electrical target aligns with operating V×I, while V1 uses calculated maximum power.",
                "Known nameplate and geometry are unavailable for external panels; no defensible common output scale.",
                "No shared locally measured wind, humidity or pressure predictors in the external release.",
                "Thirty-minute released cadence cannot verify the frozen 15-minute alert design.",
            ],
        },
    }
    return scope


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--raw", type=Path, default=Path("data/raw/external"))
    parser.add_argument("--out", type=Path, default=Path("reports/external/audit.json"))
    args = parser.parse_args()
    config = tomllib.loads(Path("configs/exploration.toml").read_text())["external"]
    zone = tomllib.loads(Path("configs/study.toml").read_text())["timezone"]
    summary = audit(acquire(args.raw, config, args.archive), config, zone)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    print(args.out)


if __name__ == "__main__":
    main()
