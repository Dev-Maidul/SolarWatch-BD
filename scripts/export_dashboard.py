"""Bundle the read-only dashboard's minimum real-data tables."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

import pandas as pd

COLUMNS = ["coverage", "reference_w", "comparison_w", "expected_w", "baseline_w", "split"]
CSV_TABLES = ("paired_days.csv", "observed_alerts.csv", "test_simulated_alerts.csv")
SOURCE_DOI = "https://doi.org/10.17632/g6pxf8nnt6.1"


def export(processed, reports, output):
    metrics_file = reports / "metrics.json"
    metrics = json.loads(metrics_file.read_text())
    if metrics["source_version"] != "g6pxf8nnt6.1":
        raise ValueError("The public dashboard requires the verified V1 rooftop run")
    windows = pd.read_parquet(processed / "dashboard_windows.parquet", columns=COLUMNS)
    holdout = windows.loc[windows.split.eq("test"), "expected_w"].notna().sum()
    if int(holdout) != metrics["partition"]["eligible_windows"]:
        raise ValueError("Dashboard holdout sample count differs from frozen metrics")
    output.mkdir(parents=True, exist_ok=True)
    gz = output / "dashboard_windows.csv.gz"
    text = windows.to_csv(index_label="timestamp", float_format="%.12g")
    gz.write_bytes(gzip.compress(text.encode(), mtime=0))
    counts = {gz.name: len(windows)}
    for filename in CSV_TABLES:
        frame = pd.read_csv(processed / filename)
        if filename == "test_simulated_alerts.csv" and not frame.status.eq("SIMULATED").all():
            raise ValueError("Simulated dashboard events require explicit labels")
        frame.to_csv(output / filename, index=False, float_format="%.12g")
        counts[filename] = len(frame)
    records = {}
    for filename, rows in counts.items():
        data = (output / filename).read_bytes()
        records[filename] = {"bytes": len(data), "rows": rows, "sha256": hashlib.sha256(data).hexdigest()}
    manifest = {
        "dataset_doi": SOURCE_DOI, "dataset_version": metrics["source_version"],
        "licence": "CC BY 4.0", "published_archive_sha256": metrics["input_sha256"],
        "frozen_protocol_sha256": metrics["protocol_sha256"],
        "metrics_sha256": hashlib.sha256(metrics_file.read_bytes()).hexdigest(),
        "files": records,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--processed", type=Path, default=Path("data/processed"))
    parser.add_argument("--reports", type=Path, default=Path("reports"))
    parser.add_argument("--out", type=Path, default=Path("app/precomputed"))
    args = parser.parse_args()
    manifest = export(args.processed, args.reports, args.out)
    print(f'Exported {sum(item["bytes"] for item in manifest["files"].values()):,} bytes.')


if __name__ == "__main__":
    main()
