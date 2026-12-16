"""Build persistent inspection alerts from paired or predicted reference output."""
import argparse
import json
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd

from solarwatch.pairing import relative_gap

EVENT_COLUMNS = [
    "method", "rule", "start", "end", "detected_at", "duration_minutes",
    "mean_gap", "minimum_coverage", "reason",
]
REASON = {
    "paired": "Inspect the comparison panel, nearby shading and logger readings.",
    "model": "Inspect the reference panel and check the weather inputs and logger readings.",
}


def with_timing(data, matched, width):
    freq = f"{width}min"
    ticks = matched.sort_values("timestamp").timestamp.reset_index(drop=True)
    window = ticks.dt.floor(freq)
    gaps = ticks.groupby(window).diff().dt.total_seconds()
    support = pd.DataFrame({"sample": ticks, "gap": gaps}).groupby(window).agg(
        first_sample=("sample", "first"), last_sample=("sample", "last"),
        internal_gap_seconds=("gap", "max"),
    )
    return data.join(support)


def signals(frame, method, q, pairing):
    settings = frame.copy()
    if method == "paired":
        expected, actual = settings.reference_w, settings.comparison_w
    else:
        expected, actual = settings.expected_w, settings.reference_w
    available = (
        settings.eligible & expected.notna() & actual.notna()
        & settings.internal_gap_seconds.fillna(0).le(q["max_gap_seconds"])
        & settings.first_sample.notna()
    )
    enough = available & expected.ge(pairing["min_reference_w"])
    gap = relative_gap(expected.where(enough), actual, pairing["min_reference_w"])
    settings["gap"] = gap
    settings["state"] = np.select(
        [~available, ~enough], ["insufficient_data", "low_expected_output"], default="eligible"
    )
    return settings[["first_sample", "last_sample", "coverage", "gap", "state"]]


def event_table(series, rule, q, pairing):
    width = pairing["window_minutes"]
    persistence = rule["persistence_minutes"]
    if persistence < width or persistence % width:
        raise ValueError("Persistence must be a positive multiple of the window width")
    within = pd.Timedelta(minutes=width)
    times = series.index.to_series()
    adjacent = (
        times.diff().eq(within) & times.dt.normalize().diff().eq(pd.Timedelta(0))
        & (series.first_sample - series.last_sample.shift()).dt.total_seconds().between(
            0, q["max_gap_seconds"]
        )
    )
    flagged = series.gap.ge(rule["threshold"])
    group = (~(flagged & flagged.shift(fill_value=False) & adjacent)).cumsum()
    events = []
    for _, run in series.loc[flagged].groupby(group):
        minutes = len(run) * width
        if minutes >= persistence:
            start = run.index[0]
            events.append({
                "method": rule["method"], "rule": rule["name"],
                "start": start, "end": run.index[-1] + within,
                "detected_at": start + pd.Timedelta(minutes=persistence), "duration_minutes": minutes,
                "mean_gap": run.gap.mean(), "minimum_coverage": run.coverage.min(),
                "reason": REASON[rule["method"]],
            })
    return pd.DataFrame(events, columns=EVENT_COLUMNS)


def eligible_days(signal):
    return signal.loc[signal.state.eq("eligible")].index.normalize().nunique()


def calibrate(frame, config):
    q, pairing, cfg = config["quality"], config["pairing"], config["alerts"]
    comparison, frozen, event_sets = [], [], []
    for method in REASON:
        signal = signals(frame, method, q, pairing)
        dates = eligible_days(signal)
        empirical = signal.gap.dropna().quantile(cfg["validation_quantile"])
        if pd.isna(empirical):
            raise ValueError(f"Validation has no eligible {method} reference for calibration")
        for name, threshold in [("fixed", cfg["fixed_gap"]), ("validated", max(0.0, float(empirical)))]:
            selected = None
            for duration in sorted(cfg["persistence_minutes"]):
                rule = {"method": method, "name": name, "threshold": threshold,
                        "persistence_minutes": duration}
                events = event_table(signal, rule, q, pairing)
                rate = len(events) / dates
                comparison.append(rule | {"validation_eligible_days": dates, "events": len(events),
                                            "alerts_per_day": rate})
                if selected is None and rate <= cfg["max_validation_alerts_per_eligible_day"]:
                    selected = (rule, events)
            selected_rule, selected_events = selected or (rule, events)
            frozen.append(selected_rule)
            if not selected_events.empty:
                event_sets.append(selected_events)
    chosen = pd.concat(event_sets, ignore_index=True) if event_sets else pd.DataFrame(columns=EVENT_COLUMNS)
    return frozen, pd.DataFrame(comparison), chosen


def alert_frame(processed, config):
    frame = pd.read_parquet(processed / "design.parquet")
    raw = pd.read_parquet(processed / "matched.parquet", columns=["timestamp"])
    return with_timing(frame, raw, config["pairing"]["window_minutes"])


def validation_inputs(processed, reports, config):
    frame = alert_frame(processed, config)
    model = json.loads((reports / "model_metadata.json").read_text())["selected_model"]
    predicted = pd.read_parquet(processed / "validation_predictions.parquet")
    frame = frame.loc[frame.split.eq("validation")].copy()
    return frame.assign(expected_w=predicted[model])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--processed", type=Path, default=Path("data/processed"))
    parser.add_argument("--reports", type=Path, default=Path("reports"))
    args = parser.parse_args()
    config = tomllib.loads(Path("configs/study.toml").read_text())
    rules, trials, events = calibrate(validation_inputs(args.processed, args.reports, config), config)
    (args.reports / "alert_rules.json").write_text(json.dumps(rules, indent=2) + "\n")
    trials.to_csv(args.reports / "alert_validation.csv", index=False)
    events.to_csv(args.processed / "validation_alerts.csv", index=False)
    print(json.dumps(rules, indent=2))


if __name__ == "__main__":
    main()
