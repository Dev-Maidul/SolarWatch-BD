"""Normalize publisher-labelled, wide V1 CSV members."""
import argparse
import io
import json
import re
import tomllib
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from solarwatch.source import verify


def timestamps(frame, schema, timezone):
    text = frame["Date"].str.strip() + " " + frame["Time"].str.strip()
    parsed = pd.Series(pd.NaT, index=frame.index, dtype="datetime64[ns]")
    for date_format in schema["date_formats"]:
        result = pd.to_datetime(text, format=f'{date_format} {schema["time_format"]}', errors="coerce")
        conflict = parsed.notna() & result.notna() & (parsed != result)
        if conflict.any():
            raise ValueError("Ambiguous date under configured formats")
        parsed = parsed.fillna(result)
    return parsed.dt.tz_localize(timezone)


def normalize(stream, name, schema, timezone):
    frame = pd.read_csv(stream, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    frame.columns = [
        " ".join(c.split()).replace("Clean Temparature", "Clean Temperature")
        for c in frame.columns
    ]
    mappings = {
        panel: schema["shared"] | {
            key.format(panel=panel): value for key, value in schema["panel_fields"].items()
        }
        for panel in schema["panels"]
    }
    expected = {"Date", "Time"}.union(*(mapping.keys() for mapping in mappings.values()))
    if frame.columns.duplicated().any() or set(frame.columns) != expected:
        raise ValueError(f"{name}: unknown CSV schema; expected difference {expected ^ set(frame)}")
    source_date = frame["Date"].copy()
    repair = schema.get("date_repairs", {}).get(name)
    if repair:
        old, new = repair
        frame["Date"] = source_date.replace(old, new)
    time = timestamps(frame, schema, timezone)
    provenance = pd.DataFrame({
        "timestamp": time,
        "source_file": name,
        "source_date": source_date,
        "date_repaired": frame["Date"].ne(source_date),
        "source_row": np.arange(len(frame), dtype="int32") + 2,
    })
    provenance["clock_reset"] = time.diff().lt(pd.Timedelta(0))
    file_date = re.search(r"/(\d+)\. [^/]+/(\d+)(?:st|nd|rd|th) ", name)
    provenance["filename_date_conflict"] = False
    if file_date:
        month, day = map(int, file_date.groups())
        provenance["filename_date_conflict"] = time.notna() & (
            time.dt.month.ne(month) | time.dt.day.ne(day)
        )
    rejects = provenance.loc[time.isna(), ["source_file", "source_row"]].copy()
    rejects["date_text"] = frame.loc[time.isna(), "Date"]
    rejects["time_text"] = frame.loc[time.isna(), "Time"]
    panels = []
    for panel, mapping in mappings.items():
        raw = frame[list(mapping)].rename(columns=mapping)
        values = raw.apply(pd.to_numeric, errors="coerce").astype(float)
        values = values.where(np.isfinite(values))
        coercion = (values.isna() & raw.apply(lambda column: column.str.strip().ne(""))).any(axis=1)
        if "short_circuit_a" in values:
            values["short_circuit_a"] *= schema["current_scale"]
        block = provenance.join(values)
        block["numeric_coercion"] = coercion
        block["panel"] = panel.lower()
        block["maintenance_role"] = {"Clean": "regularly_cleaned", "Dusty": "unmaintained"}[panel]
        panels.append(block.loc[time.notna()])
    return pd.concat(panels, ignore_index=True), rejects


def deduplicate(frame):
    keys = ["timestamp", "panel"]
    duplicate = frame.duplicated(keys, keep=False)
    candidates = frame.loc[duplicate].copy()
    values = list(frame.select_dtypes(include="floating").columns)
    conflicts = candidates.groupby(keys, observed=True)[values].transform("nunique", dropna=False)
    candidates["duplicate_conflict"] = conflicts.gt(1).any(axis=1)
    frame["duplicate_conflict"] = False
    frame.loc[candidates.index, "duplicate_conflict"] = candidates["duplicate_conflict"]
    frame["duplicated_timestamp"] = duplicate
    return frame.drop_duplicates(keys).sort_values(keys), candidates


def ingest(archive_path, output, config):
    output.mkdir(parents=True, exist_ok=True)
    files = verify(archive_path, config["source"])
    normalized, rejected = [], []
    with ZipFile(archive_path) as archive:
        for entry in sorted(files, key=lambda item: item.filename):
            if entry.filename.lower().endswith(".csv"):
                with archive.open(entry) as stream:
                    block, rejects = normalize(
                        io.BytesIO(stream.read()), entry.filename, config["ingest"], config["timezone"]
                    )
                normalized.append(block)
                rejected.append(rejects)
    staging = pd.concat(normalized, ignore_index=True)
    observations, duplicates = deduplicate(staging)
    rejects = pd.concat(rejected, ignore_index=True)
    math_ratio = observations["power_w"] / (
        observations["derived_voc_v"] * observations["short_circuit_a"]
    )
    ratio = math_ratio.replace([np.inf, -np.inf], np.nan)
    summary = {
        "raw_rows": len(staging) // 2 + len(rejects),
        "rejected_raw_rows": len(rejects),
        "expanded_rows": len(staging),
        "duplicates_removed": len(staging) - len(observations),
        "retained_rows": len(observations),
        "conflicting_retained_rows": int(observations.duplicate_conflict.sum()),
        "date_repaired_rows": int(observations.date_repaired.sum()),
        "filename_date_conflicts": int(observations.filename_date_conflict.sum()),
        "coercion_rows": int(observations.numeric_coercion.sum()),
        "median_implied_fill_factor": float(ratio.median()),
        "share_within_0_02_of_0_65": float(ratio.dropna().sub(0.65).abs().le(0.02).mean()),
        "first": observations.timestamp.min().isoformat(),
        "last": observations.timestamp.max().isoformat(),
    }
    observations.to_parquet(output / "observations.parquet", index=False)
    duplicates.to_parquet(output / "duplicates.parquet", index=False)
    rejects.to_csv(output / "rejected_timestamps.csv", index=False)
    (output / "ingest.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=Path("data/raw/primary/Solar Dataset.zip"))
    parser.add_argument("--out", type=Path, default=Path("data/processed"))
    args = parser.parse_args()
    config = tomllib.loads(Path("configs/study.toml").read_text())
    print(json.dumps(ingest(args.archive, args.out, config), indent=2))


if __name__ == "__main__":
    main()
