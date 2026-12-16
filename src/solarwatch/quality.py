"""Audit source timing and derive analysis eligibility without imputing readings."""
import argparse
import json
import tomllib
from pathlib import Path

import pandas as pd


def quality_flags(frame, q):
    frame = frame.sort_values(["panel", "timestamp"]).copy()
    t = frame.timestamp
    day = t.dt.normalize()
    interval = t.groupby([frame.panel, day]).diff().dt.total_seconds()
    equal_previous = frame.power_w.eq(frame.groupby("panel").power_w.shift())
    flat_group = (~(equal_previous & interval.between(0.001, q["max_gap_seconds"]))).cumsum()
    runs = t.groupby(flat_group)
    run_seconds = (runs.transform("max") - runs.transform("min")).dt.total_seconds()
    frame["flatline"] = run_seconds.ge(q["long_flatline_minutes"] * 60)
    frame["gap_before"] = interval.gt(q["max_gap_seconds"])
    frame["missing_power"] = frame.power_w.isna()
    frame["zero_power"] = frame.power_w.eq(0)
    frame["implausible_power"] = frame.power_w.notna() & ~frame.power_w.between(0, q["max_power_w"])
    frame["above_rating"] = frame.power_w.gt(20)
    frame["implausible_current"] = frame.short_circuit_a.notna() & ~frame.short_circuit_a.between(
        0, q["max_current_a"]
    )
    frame["outside_logging_hours"] = ~t.dt.hour.between(q["start_hour"], q["end_hour"] - 1)
    frame["outside_campaign"] = ~t.dt.strftime("%Y-%m-%d").between(
        q["campaign_start"], q["campaign_end"]
    )
    excluded = [
        "missing_power", "implausible_power", "implausible_current", "duplicate_conflict",
        "filename_date_conflict", "outside_logging_hours", "outside_campaign",
    ]
    # Store both independent flag counts and mutually exclusive losses.
    frame["exclusion"] = ""
    for flag in excluded:
        frame.loc[frame.exclusion.eq("") & frame[flag], "exclusion"] = flag
    frame["valid"] = frame.exclusion.eq("")
    return frame, interval, excluded


def matched_observations(frame):
    valid = frame.loc[frame.valid]
    clean = valid.loc[valid.panel.eq("clean")]
    dusty = valid.loc[valid.panel.eq("dusty"), ["timestamp", "power_w"]]
    return clean.merge(dusty, on="timestamp", suffixes=("", "_dusty"), validate="one_to_one").rename(
        columns={"power_w": "reference_w", "power_w_dusty": "comparison_w"}
    )


def daily_coverage(frame, matched, q):
    slot = f'{q["cadence_seconds"]}s'
    dates = pd.date_range(q["campaign_start"], q["campaign_end"], tz=frame.timestamp.dt.tz)
    expected = (q["end_hour"] - q["start_hour"]) * 3600 / q["cadence_seconds"]
    valid = frame.loc[frame.valid, ["panel", "timestamp"]]
    joint = matched[["timestamp"]].assign(panel="shared")
    slots = pd.concat([valid, joint])
    slots["slot"] = slots.timestamp.dt.floor(slot)
    slots["date"] = slots.slot.dt.normalize()
    by_day = slots.groupby(["date", "panel"]).slot.nunique().unstack(fill_value=0)
    return by_day.reindex(index=dates, columns=["clean", "dusty", "shared"]).fillna(0) / expected


def audit(processed, reports, config):
    reports.mkdir(parents=True, exist_ok=True)
    q = config["quality"]
    frame = pd.read_parquet(processed / "observations.parquet")
    flagged, intervals, excluded = quality_flags(frame, q)
    matched = matched_observations(flagged)
    coverage = daily_coverage(flagged, matched, q)
    panel_counts = flagged.groupby("panel").valid.agg(["size", "sum"]).to_dict("index")
    flags = excluded + [
        "zero_power", "above_rating", "flatline", "gap_before", "clock_reset",
        "duplicated_timestamp", "date_repaired", "numeric_coercion",
    ]
    counts = flagged[flags].sum().astype(int).to_dict()
    losses = flagged.exclusion.value_counts().drop("", errors="ignore").to_dict()
    covered = coverage.shared.ge(q["minimum_coverage"])
    actual_dates = flagged.timestamp.dt.normalize().unique()
    summary = {
        "ingestion": json.loads((processed / "ingest.json").read_text()),
        "campaign_days": len(coverage),
        "recorded_local_dates": len(actual_dates),
        "missing_days": coverage.index.difference(actual_dates).strftime("%Y-%m-%d").tolist(),
        "panel_rows": panel_counts,
        "flag_counts": counts,
        "exclusive_exclusions": losses,
        "shared_valid_timestamps": len(matched),
        "observed_daily_coverage_at_least_80_pct": int(covered.sum()),
        "mean_daily_coverage": coverage.mean().to_dict(),
        "cadence_seconds_p10_p50_p90": intervals.quantile([0.1, 0.5, 0.9]).tolist(),
    }
    (reports / "quality.json").write_text(json.dumps(summary, indent=2) + "\n")
    flagged.to_parquet(processed / "quality.parquet", index=False)
    matched.to_parquet(processed / "matched.parquet", index=False)
    coverage.rename_axis("date").to_csv(processed / "daily_coverage.csv")
    figures(flagged, coverage, reports)
    return summary


def figures(frame, coverage, output):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(10, 2.8), layout="constrained")
    ax.scatter(coverage.index, coverage.shared * 100, c="#117c91", s=9)
    ax.axhline(80, linewidth=1, linestyle="--", color="#a7403c", label="80% coverage")
    ax.set(title="Shared daylight coverage by local date", ylabel="Occupied 30 s slots (%)",
           ylim=(-4, 105), xlabel="Dhaka local date")
    ax.legend(loc="lower left")
    fig.savefig(output / "coverage.png", dpi=130)
    plt.close(fig)

    lowest_positive = coverage.loc[coverage.shared.gt(0), "shared"].idxmin()
    dates = [coverage.shared.idxmax(), lowest_positive]
    fig, axes = plt.subplots(2, 1, figsize=(10, 5.6), layout="constrained")
    for ax, date in zip(axes, dates, strict=True):
        day = frame.loc[frame.timestamp.dt.normalize().eq(date)]
        for panel, color in [("clean", "#117c91"), ("dusty", "#b45228")]:
            rows = day.loc[day.panel.eq(panel) & day.valid]
            minutes = rows.timestamp.dt.hour + rows.timestamp.dt.minute / 60
            ax.scatter(minutes, rows.power_w, s=4, color=color, label=panel.title())
        ax.set(title=f"{date.date()} · {coverage.loc[date, 'shared']:.0%} shared coverage",
               ylabel="Calculated power (W)", xlim=(6, 18), xlabel="Dhaka local hour")
        ax.legend()
    fig.savefig(output / "daily_traces.png", dpi=130)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--processed", type=Path, default=Path("data/processed"))
    parser.add_argument("--reports", type=Path, default=Path("reports"))
    args = parser.parse_args()
    config = tomllib.loads(Path("configs/study.toml").read_text())
    print(json.dumps(audit(args.processed, args.reports, config), indent=2))


if __name__ == "__main__":
    main()
