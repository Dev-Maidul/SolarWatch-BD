"""Read-only dashboard for the precomputed SolarWatch BD research outputs."""
import utils.transport
import utils.session
import os
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_BUNDLE = ROOT / "app" / "precomputed"

ZONE = "Asia/Dhaka"
COLORS = {"Clean reference": "#087986", "Dusty comparison": "#b4502a",
          "Weather model": "#614c97", "Clock median": "#687481"}
COVER = 0.8


@st.cache_data(show_spinner=False)
def parquet(path, changed_at):
    return pd.read_parquet(path)


@st.cache_data(show_spinner=False)
def csv(path, changed_at):
    return pd.read_csv(path)


def read(path):
    reader = parquet if path.suffix == ".parquet" else csv
    return reader(path, path.stat().st_mtime_ns)


def local_time(values):
    return pd.to_datetime(values, utc=True).dt.tz_convert(ZONE)


def from_range(index, start, end):
    return (index.date >= start) & (index.date <= end)


def chart_layout(fig, x, y, **kwargs):
    return fig.update_layout(
        template="plotly_white", height=320, margin={"l": 12, "r": 15, "t": 22, "b": 10},
        font={"color": "#182c37", "size": 13}, hovermode="closest",
        xaxis_title=x, yaxis_title=y, legend_title_text="",
        legend={"orientation": "h", "y": 1.13}, **kwargs
    )


def chart_lines(frame, series, y_axis, x_axis="Dhaka local date", mode="lines+markers"):
    fig = go.Figure()
    for field, name in series:
        fig.add_scatter(x=frame.index.tz_localize(None), y=frame[field], name=name,
                        mode=mode, connectgaps=False, marker={"size": 4},
                        line={"color": COLORS.get(name, "#087986"), "width": 2},
                        hovertemplate="%{x|%d %b %H:%M}<br>%{y:.2f}<extra>%{fullData.name}</extra>")
    return chart_layout(fig, x_axis, y_axis)


def overview(days):
    eligible = days.relative_gap.dropna()
    cols = st.columns(3)
    cols[0].metric("Dates with readings", f"{days.coverage.gt(0).sum()} / {len(days)}")
    cols[1].metric("Mean shared coverage", f"{days.coverage.mean():.0%}")
    cols[2].metric("Median daily signed gap", f"{eligible.median():.1%}" if len(eligible) else "Unknown")
    st.subheader("Daylight coverage")
    st.caption("Scheduled logging runs from 06:00 to 18:00 in Dhaka. The line marks 80% shared coverage.")
    formatted = days.assign(coverage_pct=days.coverage * 100)
    fig = chart_lines(formatted, [("coverage_pct", "Shared coverage")], "Coverage (%)", mode="markers")
    fig.add_hline(y=80, line_dash="dot", line_color="#b4502a")
    fig.update_yaxes(range=[-3, 104])
    st.plotly_chart(fig, use_container_width=True, key="overview_coverage")
    if not len(eligible):
        st.info("Daily gap is unknown for this range because recorded coverage or reference output is too low.")


def comparison(windows, days):
    st.subheader("Panel comparison")
    options = ["Clean reference", "Dusty comparison"]
    chosen = st.multiselect("Panels", options, default=options)
    if not chosen:
        st.info("Select a panel to show its readings.")
        return
    series = [(column, label) for column, label in zip(
        ("reference_wh", "comparison_wh"), options, strict=True
    ) if label in chosen]
    st.plotly_chart(chart_lines(days.where(days.relative_gap.notna()), series, "Calculated energy (Wh)"),
                    use_container_width=True, key="daily_energy")
    choices = days.index.date.tolist()
    with_data = days.loc[days.coverage.gt(0)].index
    default = choices.index(with_data[-1].date()) if len(with_data) else 0
    day = st.selectbox("Daily drill-down", choices, index=default, format_func=lambda date: date.isoformat())
    daily = windows.loc[windows.index.date == day]
    coverage = days.loc[days.index.date == day, "coverage"].iloc[0]
    if coverage == 0 or daily.reference_w.isna().all():
        st.info("No eligible readings on this date. Choose another local date.")
        return
    eligible = bool(days.loc[days.index.date == day, "relative_gap"].notna().iloc[0])
    status = "Daily gap available" if eligible else "Daily gap unknown"
    st.badge(f"{coverage:.0%} shared coverage · {status}", color="green" if eligible else "orange")
    st.caption("15-minute means use common timestamps. Gaps indicate missing or insufficient coverage.")
    series = [(field, label) for field, label in zip(
        ("reference_w", "comparison_w"), options, strict=True
    ) if label in chosen]
    accessible = daily.loc[:, ["coverage", "reference_w", "comparison_w"]]
    accessible = accessible.where(accessible.coverage.ge(COVER))
    st.plotly_chart(chart_lines(accessible, series, "Calculated power (W)", "Dhaka local time"),
                    use_container_width=True, key="drill_down")


def filter_events(events, start, end, method, rule, scenario):
    dates = events.start.dt.tz_convert(ZONE).dt.date
    keep = dates.between(start, end) & events.method.eq(method) & events.rule.eq(rule)
    if scenario:
        keep &= events.scenario.eq(scenario)
    return events.loc[keep].sort_values("start").reset_index(drop=True)


def alerts(processed, start, end, simulated):
    st.subheader("Inspection alerts")
    st.caption("Events are grouped persistent shortfalls. The reason field suggests what to inspect.")
    method_label = st.selectbox("Reference method", ["Paired panel", "Expected-output model"])
    rule_label = st.selectbox("Alert rule", ["Fixed benchmark", "Validation-calibrated"])
    method = "paired" if method_label == "Paired panel" else "model"
    rule = "fixed" if rule_label == "Fixed benchmark" else "validated"
    scenario = None
    name = "observed_alerts.csv"
    if simulated:
        scenario = st.selectbox("SIMULATED scenario", ["drop", "missing", "control"])
        name = "test_simulated_alerts.csv"
    if not (processed / name).exists():
        st.info("There are no precomputed alerts for this view.")
        return
    events = read(processed / name)
    for field in ["start", "end", "detected_at"]:
        events[field] = local_time(events[field])
    view = filter_events(events, start, end, method, rule, scenario)
    if view.empty:
        st.info("No alerts match these dates and filters.")
        return
    st.metric("Events in selection", len(view))
    fig = go.Figure(go.Scatter(
        x=view.start.dt.tz_localize(None), y=view.mean_gap * 100, mode="markers",
        marker={"size": 9, "color": "#b4502a" if simulated else "#087986"},
        customdata=view[["duration_minutes", "minimum_coverage"]],
        hovertemplate="Mean gap %{y:.1f}%<br>%{customdata[0]} min<br>Coverage %{customdata[1]:.0%}<extra></extra>",
    ))
    st.plotly_chart(chart_layout(fig, "Dhaka local start", "Mean shortfall (%)"),
                    use_container_width=True, key="events_chart")
    table = view.copy()
    for field in ["start", "end", "detected_at"]:
        table[field] = table[field].dt.strftime("%Y-%m-%d %H:%M %z")
    table = table.rename(columns={"mean_gap": "mean_gap_fraction", "minimum_coverage": "minimum_coverage_fraction"})
    st.dataframe(table, hide_index=True, use_container_width=True)
    prefix = "simulated" if simulated else "observed"
    st.download_button("Download filtered events (CSV)", table.to_csv(index=False),
                       file_name=f"{prefix}_solarwatch_events.csv", mime="text/csv")


def model_evaluation(windows, reports, simulated):
    st.subheader("Expected-output evaluation")
    accuracy_path = reports / "holdout_accuracy.csv"
    if not accuracy_path.exists() or "expected_w" not in windows.columns:
        st.info("Model evaluation is available after the full pipeline has produced its artefacts.")
        return
    st.caption("Frozen chronological holdout. All models use the same covered windows. Weather is available at window end.")
    accuracy = read(accuracy_path)
    overall = accuracy.loc[accuracy.scope.eq("overall"), ["model", "n", "mae_w", "rmse_w", "r2"]]
    st.dataframe(overall.round(3), hide_index=True, use_container_width=True)
    holdout = windows.loc[windows.split.eq("test") & windows.expected_w.notna()].copy()
    if len(holdout):
        error = holdout.assign(
            selected_error=(holdout.reference_w - holdout.expected_w).abs(),
            baseline_error=(holdout.reference_w - holdout.baseline_w).abs(),
        )
        daily = error.groupby(error.index.normalize())[["selected_error", "baseline_error"]].mean()
        fig = chart_lines(daily, [("selected_error", "Weather model"), ("baseline_error", "Clock median")],
                          "Daily MAE (W)")
        st.plotly_chart(fig, use_container_width=True, key="daily_model_error")
    else:
        st.info("No holdout windows fall within these dates.")
    if simulated:
        st.subheader("SIMULATED holdout detection")
        results = read(reports / "test_injection_results.csv")
        results["detected_pct"] = 100 * results.detected / results.injections
        severity = st.selectbox("Injected shortfall", sorted(results.severity.unique()), format_func=lambda x: f"{x:.0%}")
        results = results.loc[results.severity.eq(severity)].copy()
        results["variant"] = results.method.str.title() + " · " + results.rule
        fig = px.line(results, x="duration_minutes", y="detected_pct", color="variant", markers=True)
        chart_layout(fig, "Minutes", "Detected (%)")
        st.plotly_chart(fig, use_container_width=True, key="simulation_results")


def main():
    st.set_page_config(page_title="SolarWatch BD", layout="wide")
    st.markdown(
        "<style>.block-container{max-width:1120px;padding-top:2.4rem;padding-bottom:2rem}"
        "@media(max-width:600px){.block-container{padding-top:2rem;padding-left:1rem;"
        "padding-right:1rem}h1{font-size:2.1rem!important}}[data-testid=stAppDeployButton]{display:none}</style>",
        unsafe_allow_html=True,
    )
    st.title("SolarWatch BD")
    st.write("Paired rooftop solar monitoring and expected-output estimation in Dhaka.")
    reproduced = (ROOT / "artifacts/real/reports/metrics.json").is_file()
    local = ROOT / ("artifacts/real/processed" if reproduced else "data/processed")
    default = local if (local / "dashboard_windows.parquet").is_file() else PUBLIC_BUNDLE
    processed = Path(os.environ.get("SOLARWATCH_PROCESSED", default))
    default_reports = ROOT / ("artifacts/real/reports" if reproduced and processed == local else "reports")
    reports = Path(os.environ.get("SOLARWATCH_REPORTS", default_reports))
    demo = os.environ.get("SOLARWATCH_DEMO") == "1" or (processed.parent / "DEMO.txt").is_file()
    windows_path = processed / "dashboard_windows.parquet"
    if not windows_path.is_file():
        windows_path = processed / "dashboard_windows.csv.gz"
    ready = windows_path.is_file() and (processed / "paired_days.csv").is_file()
    if not ready:
        st.info("Run `make setup` and `make pipeline` to prepare the real-data dashboard.")
        if not st.checkbox("Show a synthetic demo"):
            return
        # Streamlit can run from a source checkout without installing the research package.
        package_source = str(ROOT / "src")
        if package_source not in sys.path:
            sys.path.insert(0, package_source)
        from solarwatch.demo import dashboard_demo

        demo = True
        windows, days = dashboard_demo()
    else:
        windows = read(windows_path)
        if "timestamp" in windows.columns:
            windows["timestamp"] = local_time(windows.timestamp)
            windows = windows.set_index("timestamp")
        days = read(processed / "paired_days.csv")
        days["date"] = local_time(days.date)
        days = days.set_index("date")
    if demo:
        st.warning("DEMO · Synthetic readings and simulated events.")
    first, last = days.index[0].date(), days.index[-1].date()
    date_range = st.date_input("Local date range", value=(first, last), min_value=first, max_value=last)
    if len(date_range) != 2:
        st.info("Choose both a start and an end date.")
        return
    start, end = date_range
    filtered_days = days.loc[from_range(days.index, start, end)]
    filtered_windows = windows.loc[from_range(windows.index, start, end)]
    view = st.radio("Section", ["Overview", "Panel comparison", "Alerts", "Model evaluation"],
                    horizontal=True, label_visibility="collapsed")
    if view == "Overview":
        overview(filtered_days)
    elif view == "Panel comparison":
        comparison(filtered_windows, filtered_days)
    else:
        simulated = st.toggle("Show simulated holdout scenarios", key="show_simulated") if ready else False
        if simulated:
            st.warning("SIMULATED · Controlled changes to copies of holdout readings.")
        if view == "Alerts":
            if ready:
                alerts(processed, start, end, simulated)
            else:
                st.info("Run the pipeline to prepare precomputed alert events.")
        else:
            model_evaluation(filtered_windows, reports, simulated)
    st.divider()
    if demo:
        st.caption("Synthetic demo generated by SolarWatch BD.")
    else:
        st.caption(
            "Source: Akter, Shawon and Sarker (2025), Mendeley Data V1. "
            "[Dataset](https://doi.org/10.17632/g6pxf8nnt6.1) · "
            "[CC BY 4.0](https://creativecommons.org/licenses/by/4.0). "
            "Dates normalized and verified readings paired and averaged. Daily energy integrates calculated power."
        )
    st.caption("One rooftop and two panels. Inspection alerts have unknown causes. Estimates use retrospective weather.")


if __name__ == "__main__":
    main()
