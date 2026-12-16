"""Run the project stages into a fresh real or offline DEMO output directory."""
import argparse
import copy
import json
import tomllib
from pathlib import Path

from solarwatch.alerts import calibrate, validation_inputs
from solarwatch.demo import write_demo_archive
from solarwatch.design import design
from solarwatch.evaluate import check_frozen, evaluate
from solarwatch.ingest import ingest
from solarwatch.models import train_models, validate
from solarwatch.pairing import pair
from solarwatch.quality import audit
from solarwatch.simulation import save_simulation
from solarwatch.source import acquire, sha256


def demo_config(config):
    demo = copy.deepcopy(config)
    demo["dataset_version"] = "DEMO"
    demo["quality"].update(campaign_start="2020-07-01", campaign_end="2020-07-16",
                           cadence_seconds=90, max_gap_seconds=210)
    demo["simulation"].update(drop_fractions=[0.4], repeats=1, missing_episodes=1, guard_minutes=15)
    demo["ingest"]["date_repairs"] = {}
    return demo


def pipeline(output, config_path, frozen_path, raw, archive=None, demo=False):
    processed, reports, models = (output / name for name in ("processed", "reports", "models"))
    if (reports / "metrics.json").exists():
        raise FileExistsError(f"{output} already contains a holdout. Choose a fresh run directory.")
    output.mkdir(parents=True, exist_ok=True)
    reports.mkdir(exist_ok=True)
    if demo:
        config = demo_config(tomllib.loads(config_path.read_text()))
        source = write_demo_archive(output / "DEMO.zip", config)
        config["source"].update(sha256=sha256(source), bytes=source.stat().st_size)
        frozen, digest = None, "DEMO"
    else:
        config, frozen = check_frozen(config_path, frozen_path, Path("requirements.lock"))
        digest = sha256(frozen_path)
        source = acquire(config, raw, archive)
    ingest(source, processed, config)
    audit(processed, reports, config)
    pair(processed, reports, config)
    split = design(processed, reports, config)
    train_models(processed, models, config)
    validated = validate(processed, reports, models, config)
    frame = validation_inputs(processed, reports, config)
    rules, trials, events = calibrate(frame, config)
    (reports / "alert_rules.json").write_text(json.dumps(rules, indent=2) + "\n")
    trials.to_csv(reports / "alert_validation.csv", index=False)
    events.to_csv(processed / "validation_alerts.csv", index=False)
    if demo:
        frozen = {
            "protocol_version": 1, "dataset_version": "DEMO",
            "input_sha256": config["source"]["sha256"], "seed": config["seed"],
            "partitions": split["partitions"], "selected_model": validated["selected_model"],
            "baseline": validated["baseline"], "features": validated["features"], "rules": rules,
        }
        (output / "DEMO.txt").write_text("DEMO. Synthetic fixture. Results are not research findings.\n")
    elif frozen["rules"] != rules or frozen["selected_model"] != validated["selected_model"]:
        raise ValueError("Validation did not reproduce the frozen selection")
    save_simulation(frame, frozen["rules"], config, "validation", processed, reports)
    evaluate(processed, reports, models, config, frozen, digest)
    return reports / "metrics.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=Path("configs/study.toml"))
    parser.add_argument("--frozen", type=Path, default=Path("configs/frozen.json"))
    parser.add_argument("--raw", type=Path, default=Path("data/raw/primary"))
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    print(pipeline(args.out, args.config, args.frozen, args.raw, args.archive, args.demo))


if __name__ == "__main__":
    main()
