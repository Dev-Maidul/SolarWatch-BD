"""Run the locked chronological holdout and prepare read-only dashboard artefacts."""
import argparse
import json
import tomllib
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from solarwatch.alerts import alert_frame, eligible_days, event_table, signals
from solarwatch.models import predictions, score_predictions
from solarwatch.simulation import save_simulation
from solarwatch.source import sha256


def check_frozen(config_path, frozen_path, lock_path):
    frozen = json.loads(frozen_path.read_text())
    for field, path in [
        ("study_config_sha256", config_path), ("dependency_lock_sha256", lock_path),
    ]:
        if frozen[field] != sha256(path):
            raise ValueError(f"Frozen protocol mismatch for {path}")
    config = tomllib.loads(config_path.read_text())
    if (frozen["input_sha256"], frozen["seed"]) != (config["source"]["sha256"], config["seed"]):
        raise ValueError("Frozen source or seed mismatch")
    return config, frozen


def observed_alerts(all_windows, frozen, config, processed):
    q, pairing = config["quality"], config["pairing"]
    observed, summaries, states = [], [], []
    for rule in frozen["rules"]:
        method = rule["method"]
        for partition in ("train", "validation", "test"):
            windows = all_windows.loc[all_windows.split.eq(partition)]
            eligible = signals(windows, method, q, pairing)
            events = event_table(eligible, rule, q, pairing)
            if not events.empty:
                observed.append(events.assign(partition=partition, evidence="OBSERVED"))
            states.append(eligible[["state", "gap"]].assign(method=method, partition=partition, rule=rule["name"]))
            if partition == "test":
                dates = eligible_days(eligible)
                summaries.append({
                    "partition": "test", "evidence": "OBSERVED", "method": method,
                    "rule": rule["name"], "events": len(events), "eligible_days": dates,
                    "events_per_eligible_day": len(events) / dates if dates else None,
                })
    if observed:
        pd.concat(observed, ignore_index=True).to_csv(processed / "observed_alerts.csv", index=False)
    else:
        events.assign(partition=pd.Series(dtype=str), evidence=pd.Series(dtype=str)).to_csv(
            processed / "observed_alerts.csv", index=False
        )
    pd.concat(states).to_parquet(processed / "alert_states.parquet")
    return summaries


def evaluate(processed, reports, model_dir, config, frozen, protocol_sha):
    metrics_path = reports / "metrics.json"
    if metrics_path.exists():
        raise FileExistsError(f"Existing holdout at {metrics_path}. Use a fresh output directory to reproduce.")
    split = json.loads((reports / "split.json").read_text())
    if split["partitions"] != frozen["partitions"] or split["input_sha256"] != frozen["input_sha256"]:
        raise ValueError("Prepared split differs from the frozen holdout design")
    bundle = joblib.load(model_dir / "models.joblib")
    model_fields = {name: spec["fields"] for name, spec in bundle["models"].items()}
    if model_fields != frozen["features"] or bundle["train_windows"] != frozen["partitions"]["train"]["eligible_windows"]:
        raise ValueError("Trained model does not match the frozen feature policy or split")
    all_windows = alert_frame(processed, config)
    frame = all_windows.loc[all_windows.split.eq("test") & all_windows.eligible]
    estimate = predictions(frame, bundle["models"], config)
    cutoff = config["quality"]["minimum_coverage"]
    grouping = {
        "overall": np.repeat("all", len(frame)),
        "month": frame.index.strftime("%Y-%m"),
        "coverage": np.where(frame.coverage.ge(0.98), "98–100%", f"{cutoff:.0%} to <98%"),
    }
    scores = score_predictions(frame, estimate, grouping)
    scores.to_csv(reports / "holdout_accuracy.csv", index=False)
    selected, baseline = frozen["selected_model"], frozen["baseline"]
    holdout = all_windows.loc[all_windows.split.eq("test")].assign(expected_w=estimate[selected])
    simulations = save_simulation(holdout, frozen["rules"], config, "test", processed, reports)
    observed_mask = all_windows.eligible & ~all_windows.split.isin(["test", "unrecorded"])
    observed_estimates = predictions(all_windows.loc[observed_mask], bundle["models"], config)
    all_windows["expected_w"] = pd.concat([observed_estimates[selected], estimate[selected]])
    all_windows["baseline_w"] = pd.concat([observed_estimates[baseline], estimate[baseline]])
    all_windows.to_parquet(processed / "dashboard_windows.parquet")
    observed = observed_alerts(all_windows, frozen, config, processed)
    public_events = [{
        "partition": "test", "evidence": "SIMULATED", "method": row.method, "rule": row.rule,
        "injected_drops": row.drop_injections, "detected_drops": row.detected, "late_overlaps": row.late_overlaps,
        "eligible_days": row.eligible_days, "unmatched_alerts": row.unmatched_alerts,
        "unmatched_alerts_per_eligible_day": row.unmatched_alerts_per_eligible_day,
        "control_alerts": row.control_alerts, "control_eligible_days": row.control_eligible_days,
    } for row in simulations.itertuples()]
    pd.DataFrame(observed + public_events).to_csv(reports / "events_summary.csv", index=False)
    paired_days = pd.read_csv(processed / "paired_days.csv", parse_dates=["date"])
    paired_days["date"] = paired_days.date.dt.tz_convert(config["timezone"])
    test_days = holdout.index.normalize().unique()
    gaps = paired_days.loc[paired_days.date.isin(test_days), "relative_gap"].dropna()
    overall = scores.loc[scores.scope.eq("overall")]
    accuracy_summary = json.loads(overall[["model", "n", "mae_w", "rmse_w", "r2"]].to_json(
        orient="records", double_precision=14
    ))
    metrics = {
        "protocol_version": frozen["protocol_version"], "protocol_sha256": protocol_sha,
        "source_version": frozen["dataset_version"], "input_sha256": frozen["input_sha256"],
        "command": "make evaluate", "partition": frozen["partitions"]["test"],
        "seed": frozen["seed"], "selected_model": selected, "baseline": baseline,
        "observed_paired": {
            "eligible_days": len(gaps), "negative_gap_days": int(gaps.lt(0).sum()),
            "median_daily_signed_gap": float(gaps.median()) if len(gaps) else None,
        },
        "expected_output_accuracy": {"unit": "W", "sample": "shared eligible 15-minute windows",
                                     "models": accuracy_summary},
        "simulated_detection": simulations.to_dict("records"),
    }
    holdout_figure(scores, simulations, selected, baseline, reports / "holdout.png")
    metrics_path.write_text(json.dumps(metrics, indent=2, allow_nan=False) + "\n")
    return metrics


def holdout_figure(scores, simulations, selected, baseline, destination):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4), layout="constrained")
    month = scores.loc[scores.scope.eq("month")].pivot(index="group", columns="model", values="mae_w")
    axes[0].plot(month.index, month[baseline], "o-", label="Clock median", color="#656d78")
    axes[0].plot(month.index, month[selected], "o-", label=selected.replace("_", " "), color="#117c91")
    axes[0].set(title="Holdout estimation error", ylabel="Mean absolute error (W)", xlabel="Dhaka month")
    axes[0].legend()
    labels = simulations.method.str.title() + " · " + simulations.rule
    axes[1].barh(labels, simulations.detected / simulations.drop_injections * 100, color="#117c91")
    axes[1].set(title="Simulated holdout drops", xlabel="On-time detection (%)", xlim=(0, 100))
    fig.savefig(destination, dpi=130)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--processed", type=Path, default=Path("data/processed"))
    parser.add_argument("--reports", type=Path, default=Path("reports"))
    parser.add_argument("--models", type=Path, default=Path("models"))
    parser.add_argument("--config", type=Path, default=Path("configs/study.toml"))
    parser.add_argument("--frozen", type=Path, default=Path("configs/frozen.json"))
    args = parser.parse_args()
    config, frozen = check_frozen(args.config, args.frozen, Path("requirements.lock"))
    print(json.dumps(evaluate(
        args.processed, args.reports, args.models, config, frozen, sha256(args.frozen)
    ), indent=2))


if __name__ == "__main__":
    main()
