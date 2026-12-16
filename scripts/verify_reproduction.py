"""Compare freshly generated numeric evidence with the locked research snapshot."""
import argparse
import json
import math
from pathlib import Path

import pandas as pd

TOLERANCE = 1e-9
JSON_FILES = [
    "metrics.json", "quality.json", "paired_summary.json", "split.json", "model_metadata.json",
    "alert_rules.json",
]
CSV_FILES = [
    "paired_monthly.csv", "validation.csv", "alert_validation.csv", "validation_injection_results.csv",
    "validation_injection_summary.csv", "holdout_accuracy.csv", "events_summary.csv",
    "test_injection_results.csv", "test_injection_summary.csv",
]


def compare_values(expected, actual, key):
    if type(expected) is not type(actual):
        raise AssertionError(f"Type differs at {key}: {type(expected)} versus {type(actual)}")
    if isinstance(expected, dict):
        if expected.keys() != actual.keys():
            raise AssertionError(f"Keys differ at {key}")
        for field in expected:
            compare_values(expected[field], actual[field], f"{key}.{field}")
    elif isinstance(expected, list):
        if len(expected) != len(actual):
            raise AssertionError(f"Length differs at {key}")
        for i, (left, right) in enumerate(zip(expected, actual, strict=True)):
            compare_values(left, right, f"{key}[{i}]")
    elif isinstance(expected, float):
        if not math.isclose(expected, actual, rel_tol=TOLERANCE, abs_tol=TOLERANCE):
            raise AssertionError(f"Numeric mismatch at {key}: {expected} versus {actual}")
    elif expected != actual:
        raise AssertionError(f"Mismatch at {key}: {expected} versus {actual}")


def verify(snapshot, run):
    for name in JSON_FILES:
        compare_values(json.loads((snapshot / name).read_text()), json.loads((run / name).read_text()), name)
    for name in CSV_FILES:
        left, right = (pd.read_csv(folder / name) for folder in (snapshot, run))
        if name == "validation.csv":
            left, right = (frame.drop(columns="fit_seconds") for frame in (left, right))
        pd.testing.assert_frame_equal(left, right, check_exact=False, rtol=TOLERANCE, atol=TOLERANCE, obj=name)
    print(f"Verified {len(JSON_FILES) + len(CSV_FILES)} artefacts with rtol={TOLERANCE:g}, atol={TOLERANCE:g}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_reports", type=Path)
    parser.add_argument("--snapshot", type=Path, default=Path("reports"))
    args = parser.parse_args()
    verify(args.snapshot, args.run_reports)


if __name__ == "__main__":
    main()
