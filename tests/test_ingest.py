import io
import tomllib
from pathlib import Path

import pandas as pd
import pytest

from solarwatch.ingest import deduplicate, normalize, timestamps

CONFIG = tomllib.loads(Path("configs/study.toml").read_text())


def test_explicit_date_semantics():
    frame = pd.DataFrame({"Date": ["4/5/2020", "2020-04-05", ""], "Time": ["1:00:01 PM"] * 3})
    result = timestamps(frame, CONFIG["ingest"], CONFIG["timezone"])
    assert result.iloc[0] == result.iloc[1]
    assert result.iloc[0].isoformat() == "2020-04-05T13:00:01+06:00"
    assert pd.isna(result.iloc[2])
    schema = CONFIG["ingest"] | {"date_formats": ["%m/%d/%Y", "%d/%m/%Y"]}
    with pytest.raises(ValueError, match="Ambiguous"):
        timestamps(frame, schema, CONFIG["timezone"])


def test_missing_schema_and_numeric_coercion():
    schema = CONFIG["ingest"]
    with pytest.raises(ValueError, match="unknown CSV schema"):
        normalize(io.BytesIO(b"Date,Time\n2020-01-01,1:00:01 PM\n"), "demo.csv", schema, "Asia/Dhaka")
    cols = list(schema["shared"])
    cols += [k.format(panel=p) for p in schema["panels"] for k in schema["panel_fields"]]
    values = ["bad" if x == "Clean Current" else "100" for x in cols]
    csv = f'Date,Time,{",".join(cols)}\n2020-01-01,1:00:01 PM,{",".join(values)}\n'
    frame, rejected = normalize(io.BytesIO(csv.encode()), "demo.csv", schema, "Asia/Dhaka")
    assert frame.numeric_coercion.tolist() == [True, False]
    assert frame.short_circuit_a.iloc[1] == 0.1
    assert rejected.empty


def test_conflicting_duplicates_remain_traceable():
    frame = pd.DataFrame({
        "timestamp": [1, 1, 2, 2], "panel": ["clean"] * 4, "power_w": [0., 1., 0., 0.],
    })
    retained, candidates = deduplicate(frame)
    assert retained.duplicate_conflict.tolist() == [True, False]
    assert len(candidates) == 4
