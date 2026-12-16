"""Inject labelled drops and outages into copies of shared daylight windows."""
import argparse
import itertools
import json
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment

from solarwatch.alerts import EVENT_COLUMNS, eligible_days, event_table, signals, validation_inputs

LABEL_COLUMNS = ["injection_id", "scenario", "start", "end", "severity", "duration_minutes"]


def labels_for(frame, config, rng):
    pairing, settings = config["pairing"], config["simulation"]
    width = pairing["window_minutes"]
    step = pd.Timedelta(minutes=width)
    guard = pd.Timedelta(minutes=settings["guard_minutes"])
    potential = signals(frame, "paired", config["quality"], pairing)
    times = potential.index
    # Label selection uses observed reference output and timing, independently of model predictions.
    eligible = potential.state.eq("eligible").to_numpy()
    continuity = (
        times.to_series().diff().eq(step)
        & times.to_series().dt.normalize().diff().eq(pd.Timedelta(0))
        & (potential.first_sample - potential.last_sample.shift()).dt.total_seconds().between(
            0, config["quality"]["max_gap_seconds"]
        )
    ).to_numpy()
    cases = [(d, s, "drop") for d, s, _ in itertools.product(
        settings["duration_minutes"], settings["drop_fractions"], range(settings["repeats"])
    )]
    cases += [(settings["missing_duration_minutes"], 0.0, "missing")] * settings["missing_episodes"]
    labels = []
    used = np.zeros(len(times), dtype=bool)
    starts_by_length = {}
    for duration, severity, scenario in sorted(cases, reverse=True):
        if duration < width or duration % width:
            raise ValueError("Simulation durations must be positive multiples of the window width")
        count = duration // width
        if duration not in starts_by_length:
            starts_by_length[duration] = [
                i for i in range(len(times) - count + 1)
                if eligible[i:i + count].all() and continuity[i + 1:i + count].all()
            ]
        possible = [i for i in starts_by_length[duration] if not used[i:i + count].any()]
        if not possible:
            raise ValueError(f"Insufficient eligible daylight for {duration}-minute injections")
        start_index = int(rng.choice(possible))
        start = times[start_index]
        end = times[start_index + count - 1] + step
        used |= (times >= start - guard) & (times < end + guard)
        labels.append({"injection_id": len(labels) + 1, "scenario": scenario, "start": start,
                       "end": end, "severity": severity, "duration_minutes": duration})
    return pd.DataFrame(labels, columns=LABEL_COLUMNS).sort_values("start")


def inject(frame, labels, method, noise, scenario):
    modified = frame.copy()
    target = "comparison_w" if method == "paired" else "reference_w"
    if method == "paired":
        modified[target] = modified.reference_w.mul(noise).clip(lower=0)
    for case in labels.loc[labels.scenario.eq(scenario)].itertuples():
        within = (modified.index >= case.start) & (modified.index < case.end)
        if scenario == "missing":
            modified.loc[within, "eligible"] = False
            modified.loc[within, "coverage"] = 0.0
            modified.loc[within, target] = np.nan
        else:
            modified.loc[within, target] *= 1 - case.severity
    return modified


def match_events(events, labels):
    labels = labels.reset_index(drop=True)
    events = events.reset_index(drop=True)
    size = min(len(labels), len(events))
    scores = np.zeros((len(labels), len(events)))
    late = set()
    for i, case in enumerate(labels.itertuples()):
        overlaps = (events.start < case.end) & (events.end > case.start)
        on_time = events.detected_at.between(case.start, case.end)
        for j in events.index[overlaps & on_time]:
            event = events.loc[j]
            overlap = min(case.end, event.end) - max(case.start, event.start)
            scores[i, j] = size + 1 + overlap / (case.end - case.start)
        if (overlaps & events.detected_at.gt(case.end)).any():
            late.add(i)
    rows, columns = linear_sum_assignment(scores, maximize=True)
    mapping = {i: j for i, j in zip(rows, columns, strict=True) if scores[i, j] > 0}
    output = labels.copy()
    output["detected"] = [i in mapping for i in labels.index]
    output["uncredited_late_overlap"] = [i in late and i not in mapping for i in labels.index]
    output["delay_minutes"] = [
        (events.loc[mapping[i], "detected_at"] - case.start).total_seconds() / 60
        if i in mapping else np.nan
        for i, case in enumerate(labels.itertuples())
    ]
    return output, len(events) - len(mapping)


def simulate(frame, rules, config, partition):
    seed = np.random.SeedSequence([config["seed"], {"validation": 0, "test": 1}[partition]])
    rng = np.random.default_rng(seed)
    labels = labels_for(frame, config, rng)
    noise = rng.normal(1.0, config["simulation"]["comparison_noise_sd"], size=len(frame))
    q, pairing = config["quality"], config["pairing"]
    level_rows, summaries, alerts, matches = [], [], [], []
    for method in sorted({rule["method"] for rule in rules}):
        input_sets = {scenario: inject(frame, labels, method, noise, scenario)
                      for scenario in ("control", "drop", "missing")}
        signal = {scenario: signals(dataset, method, q, pairing) for scenario, dataset in input_sets.items()}
        for rule in (r for r in rules if r["method"] == method):
            name = rule["name"]
            tables = {key: event_table(value, rule, q, pairing) for key, value in signal.items()}
            for scenario, table in tables.items():
                if not table.empty:
                    alerts.append(table.assign(scenario=scenario))
            outcomes, unmatched = match_events(tables["drop"], labels.loc[labels.scenario.eq("drop")])
            matches.append(outcomes.assign(method=method, rule=name))
            missing_cases = labels.loc[labels.scenario.eq("missing")]
            missing_support = [
                signal["missing"].loc[(frame.index >= case.start) & (frame.index < case.end), "state"]
                .eq("insufficient_data").all()
                for case in missing_cases.itertuples()
            ]
            missing_events = tables["missing"]
            missing_overlaps = sum(
                ((missing_events.start < case.end) & (missing_events.end > case.start)).any()
                for case in missing_cases.itertuples()
            )
            dates = eligible_days(signal["drop"])
            control_dates = eligible_days(signal["control"])
            results = {
                "partition": partition, "status": "SIMULATED", "method": method, "rule": name,
                "drop_injections": len(outcomes), "detected": int(outcomes.detected.sum()),
                "late_overlaps": int(outcomes.uncredited_late_overlap.sum()),
                "unmatched_alerts": unmatched, "eligible_days": dates,
                "unmatched_alerts_per_eligible_day": unmatched / dates if dates else None,
                "control_alerts": len(tables["control"]), "control_eligible_days": control_dates,
                "missing_injections": len(missing_support),
                "missing_injections_marked_insufficient": int(sum(missing_support)),
                "missing_injections_with_alert_overlap": int(missing_overlaps),
            }
            summaries.append(results)
            for (severity, duration), group in outcomes.groupby(["severity", "duration_minutes"]):
                level_rows.append({
                    "partition": partition, "status": "SIMULATED", "method": method, "rule": name,
                    "severity": severity, "duration_minutes": duration, "injections": len(group),
                    "detected": int(group.detected.sum()),
                    "median_delay_minutes": group.delay_minutes.median() if group.detected.any() else np.nan,
                })
    return labels, pd.DataFrame(summaries), pd.DataFrame(level_rows), alerts, matches


def save_simulation(frame, rules, config, partition, processed, reports):
    labels, summary, levels, alerts, matches = simulate(frame, rules, config, partition)
    labels.assign(status="SIMULATED").to_csv(processed / f"{partition}_injections.csv", index=False)
    all_alerts = pd.concat(alerts, ignore_index=True) if alerts else pd.DataFrame(
        columns=[*EVENT_COLUMNS, "scenario"]
    )
    all_alerts.assign(status="SIMULATED").to_csv(
        processed / f"{partition}_simulated_alerts.csv", index=False
    )
    pd.concat(matches, ignore_index=True).assign(status="SIMULATED").to_csv(
        processed / f"{partition}_simulated_matches.csv", index=False
    )
    levels.to_csv(reports / f"{partition}_injection_results.csv", index=False)
    summary.to_csv(reports / f"{partition}_injection_summary.csv", index=False)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--processed", type=Path, default=Path("data/processed"))
    parser.add_argument("--reports", type=Path, default=Path("reports"))
    args = parser.parse_args()
    config = tomllib.loads(Path("configs/study.toml").read_text())
    rules = json.loads((args.reports / "alert_rules.json").read_text())
    frame = validation_inputs(args.processed, args.reports, config)
    summary = save_simulation(frame, rules, config, "validation", args.processed, args.reports)
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
