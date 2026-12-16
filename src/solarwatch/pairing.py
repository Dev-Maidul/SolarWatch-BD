"""Compute matched daylight window gaps and daily calculated energy."""
import argparse
import json
import tomllib
from pathlib import Path

import pandas as pd


def relative_gap(reference, comparison, cutoff):
    denominator = reference.where(reference.ge(cutoff) & reference.gt(0))
    return (denominator - comparison) / denominator


def daylight_grid(dates, q, width):
    starts = pd.DatetimeIndex(dates) + pd.Timedelta(hours=q["start_hour"])
    offsets = pd.to_timedelta(range(0, (q["end_hour"] - q["start_hour"]) * 60, width), unit="min")
    return pd.DatetimeIndex([start + offset for start in starts for offset in offsets], name="timestamp")


def paired_windows(matched, dates, q, config):
    width = config["window_minutes"]
    freq = f"{width}min"
    frame = matched.assign(
        window=matched.timestamp.dt.floor(freq),
        slot=matched.timestamp.dt.floor(f'{q["cadence_seconds"]}s'),
    )
    windows = frame.groupby("window").agg(
        reference_w=("reference_w", "mean"), comparison_w=("comparison_w", "mean"),
        n=("timestamp", "size"), occupied_slots=("slot", "nunique"),
    ).reindex(daylight_grid(dates, q, width))
    windows[["n", "occupied_slots"]] = windows[["n", "occupied_slots"]].fillna(0).astype(int)
    windows["coverage"] = windows.occupied_slots / (width * 60 / q["cadence_seconds"])
    enough = windows.coverage.ge(q["minimum_coverage"])
    windows["relative_gap"] = relative_gap(
        windows.reference_w.where(enough), windows.comparison_w, config["min_reference_w"]
    )
    return windows


def daily_energy(matched, coverage, q, config):
    frame = matched.sort_values("timestamp").set_index("timestamp")
    date = frame.index.normalize()
    hours = frame.index.to_series().diff().dt.total_seconds() / 3600
    same_day = pd.Series(date, index=frame.index).diff().eq(pd.Timedelta(0))
    use = same_day & hours.gt(0) & hours.le(q["max_gap_seconds"] / 3600)
    power = frame[["reference_w", "comparison_w"]]
    integrals = ((power + power.shift()) / 2).mul(hours.where(use), axis="index")
    integrals = integrals.rename(columns={"reference_w": "reference_wh", "comparison_w": "comparison_wh"})
    integrals["matched_hours"] = hours.where(use)
    daily = integrals.groupby(date).sum(min_count=1).reindex(coverage.index)
    daily["coverage"] = coverage
    min_hours = (q["end_hour"] - q["start_hour"]) * q["minimum_coverage"]
    eligible = daily.coverage.ge(q["minimum_coverage"]) & daily.matched_hours.ge(min_hours)
    eligible &= daily.reference_wh.ge(daily.matched_hours * config["min_reference_w"])
    daily["relative_gap"] = relative_gap(daily.reference_wh.where(eligible), daily.comparison_wh, 0)
    return daily.rename_axis("date")


def pair(processed, reports, config):
    q, settings = config["quality"], config["pairing"]
    matched = pd.read_parquet(processed / "matched.parquet")
    coverage = pd.read_csv(processed / "daily_coverage.csv", parse_dates=["date"], index_col="date")
    coverage.index = coverage.index.tz_convert(config["timezone"])
    windows = paired_windows(matched, coverage.index, q, settings)
    days = daily_energy(matched, coverage.shared, q, settings)
    month = days.groupby(days.index.strftime("%Y-%m"))
    monthly = month.agg(
        campaign_days=("coverage", "size"), median_coverage=("coverage", "median"),
        eligible_days=("relative_gap", "count"), median_relative_gap=("relative_gap", "median"),
    ).rename_axis("month")
    eligible = days.relative_gap.notna()
    repaired_days = matched.loc[matched.date_repaired, "timestamp"].dt.normalize().unique()
    sensitivity = days.loc[~days.index.isin(repaired_days), "relative_gap"].dropna()
    window_gaps = windows.relative_gap.dropna()
    summary = {
        "window_minutes": settings["window_minutes"], "min_reference_w": settings["min_reference_w"],
        "candidate_windows": len(windows), "eligible_windows": len(window_gaps),
        "low_reference_covered_windows": int((
            windows.coverage.ge(q["minimum_coverage"])
            & windows.reference_w.lt(settings["min_reference_w"])
        ).sum()),
        "eligible_daily_gaps": int(eligible.sum()),
        "median_daily_gap": float(days.relative_gap.median()),
        "negative_daily_gaps": int(days.relative_gap.lt(0).sum()),
        "median_window_gap": float(window_gaps.median()),
        "negative_window_gaps": int(window_gaps.lt(0).sum()),
        "reference_wh_on_eligible_days": float(days.loc[eligible, "reference_wh"].sum()),
        "comparison_wh_on_eligible_days": float(days.loc[eligible, "comparison_wh"].sum()),
        "eligible_days_without_repair": len(sensitivity),
        "median_daily_gap_without_repaired_dates": float(sensitivity.median()),
    }
    windows.to_parquet(processed / "paired_windows.parquet")
    days.to_csv(processed / "paired_days.csv")
    monthly.to_csv(reports / "paired_monthly.csv")
    (reports / "paired_summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    paired_figure(days, monthly, reports)
    return summary


def paired_figure(days, monthly, output):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(3, 1, figsize=(10, 8), layout="constrained")
    eligible = days.relative_gap.notna()
    for column, label, color in [
        ("reference_wh", "Clean reference", "#117c91"), ("comparison_wh", "Dusty comparison", "#b45228"),
    ]:
        axes[0].scatter(days.index[eligible], days.loc[eligible, column], s=8, color=color, label=label)
    axes[0].set(ylabel="Calculated energy (Wh)", title="Matched daylight energy on eligible dates")
    axes[0].legend(loc="upper right")
    axes[1].scatter(days.index, days.relative_gap * 100, s=9, c="#117c91")
    axes[1].axhline(0, color="#777777", linewidth=1)
    axes[1].set(ylabel="Relative gap (%)", title="Daily signed gap on eligible dates")
    axes[2].bar(monthly.index, monthly.median_coverage * 100, color="#117c91")
    axes[2].set(ylabel="Median coverage (%)", title="Daylight coverage across all campaign dates", ylim=(0, 105))
    axes[2].tick_params(axis="x", labelrotation=45)
    fig.savefig(output / "paired.png", dpi=130)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--processed", type=Path, default=Path("data/processed"))
    parser.add_argument("--reports", type=Path, default=Path("reports"))
    args = parser.parse_args()
    config = tomllib.loads(Path("configs/study.toml").read_text())
    print(json.dumps(pair(args.processed, args.reports, config), indent=2))


if __name__ == "__main__":
    main()
