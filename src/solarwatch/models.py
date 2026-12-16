"""Fit CPU baselines and compare them on matched validation windows."""
import argparse
import json
import time
import tomllib
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn import __version__ as sklearn_version
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from solarwatch.design import feature_lists

BASELINE = "clock_median"
MODEL_ORDER = (BASELINE, "ridge_time", "ridge_weather", "hist_weather")


def fit_models(train, config):
    time_fields, weather = feature_lists(config["evaluation"])
    fields = list(time_fields)
    extra = fields + list(weather)
    settings = config["models"]
    target = train.reference_w
    before = time.perf_counter()
    clock = train.groupby("clock_bin").reference_w.median()
    fitted = {BASELINE: {
        "clock": clock, "fallback": float(target.median()), "fields": ["clock_bin"],
    }}
    timings = {BASELINE: time.perf_counter() - before}
    candidates = {
        "ridge_time": (fields, [StandardScaler(), Ridge(alpha=settings["ridge_alpha"])]),
        "ridge_weather": (
            extra, [SimpleImputer(strategy="median"), StandardScaler(), Ridge(alpha=settings["ridge_alpha"])],
        ),
        "hist_weather": (extra, [HistGradientBoostingRegressor(
            max_iter=settings["tree_max_iter"], max_leaf_nodes=settings["tree_max_leaf_nodes"],
            min_samples_leaf=settings["tree_min_samples_leaf"], learning_rate=0.07,
            early_stopping=False, random_state=config["seed"],
        )]),
    }
    for name, (columns, stages) in candidates.items():
        before = time.perf_counter()
        with threadpool_limits(limits=settings["threads"]):
            pipeline = make_pipeline(*stages).fit(train[columns], target)
        timings[name] = time.perf_counter() - before
        fitted[name] = {"pipeline": pipeline, "fields": columns}
    return fitted, timings


def predictions(frame, fitted, config):
    predicted = {}
    for name, model in fitted.items():
        if name == BASELINE:
            values = frame.clock_bin.map(model["clock"]).fillna(model["fallback"]).to_numpy()
        else:
            with threadpool_limits(limits=config["models"]["threads"]):
                values = model["pipeline"].predict(frame[model["fields"]])
        predicted[name] = np.clip(values, 0, None)
    return pd.DataFrame(predicted, index=frame.index)


def accuracy(actual, predicted):
    return {
        "n": len(actual),
        "mae_w": mean_absolute_error(actual, predicted),
        "rmse_w": root_mean_squared_error(actual, predicted),
        "r2": r2_score(actual, predicted) if len(actual) > 1 and actual.nunique() > 1 else np.nan,
    }


def score_predictions(frame, predicted, groups):
    rows = []
    for scope, labels in groups.items():
        for label, subset in frame.groupby(labels, sort=True):
            for name in predicted:
                rows.append({"scope": scope, "group": label, "model": name, **accuracy(
                    subset.reference_w, predicted.loc[subset.index, name]
                )})
    return pd.DataFrame(rows)


def chosen_model(scores, tolerance):
    overall = scores.loc[scores.scope.eq("overall")].set_index("model").mae_w
    best = overall.min()
    return next(name for name in MODEL_ORDER if overall[name] <= best + tolerance)


def train_models(processed, model_dir, config):
    model_dir.mkdir(parents=True, exist_ok=True)
    frame = pd.read_parquet(processed / "design.parquet")
    train = frame.loc[frame.split.eq("train") & frame.eligible]
    fitted, timings = fit_models(train, config)
    bundle = {"models": fitted, "runtime_seconds": timings, "train_windows": len(train)}
    joblib.dump(bundle, model_dir / "models.joblib")
    return bundle


def validate(processed, reports, model_dir, config):
    bundle = joblib.load(model_dir / "models.joblib")
    data = pd.read_parquet(processed / "design.parquet")
    validation = data.loc[data.split.eq("validation") & data.eligible].copy()
    predicted = predictions(validation, bundle["models"], config)
    clock = pd.cut(validation.clock_bin, bins=[0, 540, 720, 900, 1440], right=False,
                   labels=["06–09", "09–12", "12–15", "15–18"])
    scores = score_predictions(validation, predicted, {
        "overall": np.repeat("all", len(validation)), "local_hours": clock.astype(str),
    })
    scores["fit_seconds"] = scores.model.map(bundle["runtime_seconds"])
    chosen = chosen_model(scores, config["models"]["tie_mae_w"])
    details = {
        "selected_model": chosen, "baseline": BASELINE,
        "selection_rule": "First candidate in complexity order within tolerance of minimum validation MAE",
        "tolerance_w": config["models"]["tie_mae_w"], "scikit_learn": sklearn_version,
        "train_windows": bundle["train_windows"], "validation_windows": len(validation),
        "features": {name: model["fields"] for name, model in bundle["models"].items()},
        "seed": config["seed"], "training_input_sha256": config["source"]["sha256"],
    }
    scores.to_csv(reports / "validation.csv", index=False)
    (reports / "model_metadata.json").write_text(json.dumps(details, indent=2) + "\n")
    predicted.to_parquet(processed / "validation_predictions.parquet")
    residual_figure(validation, predicted, chosen, reports / "validation_residuals.png")
    return details


def residual_figure(frame, predicted, chosen, destination):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(9.5, 3.4), layout="constrained")
    ax.scatter(frame.clock_bin / 60 + 0.125, frame.reference_w - predicted[chosen],
               s=8, alpha=0.25, c="#117c91")
    ax.axhline(0, color="#a7403c", linewidth=1)
    ax.set(title=f"Validation residuals · {chosen.replace('_', ' ')}",
           xlabel="Dhaka local hour", ylabel="Observed minus estimated (W)")
    fig.savefig(destination, dpi=130)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["train", "validate"])
    parser.add_argument("--processed", type=Path, default=Path("data/processed"))
    parser.add_argument("--reports", type=Path, default=Path("reports"))
    parser.add_argument("--models", type=Path, default=Path("models"))
    args = parser.parse_args()
    config = tomllib.loads(Path("configs/study.toml").read_text())
    if args.step == "train":
        bundle = train_models(args.processed, args.models, config)
        print(f'Trained on {bundle["train_windows"]} windows. Runtime (s): {bundle["runtime_seconds"]}')
    else:
        print(json.dumps(validate(args.processed, args.reports, args.models, config), indent=2))


if __name__ == "__main__":
    main()
