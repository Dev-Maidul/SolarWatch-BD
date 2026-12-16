VENV ?= .venv
PYTHON ?= python3
BIN = $(VENV)/bin

.PHONY: help setup lint test
help:
	@printf '%s\n' 'make setup  Create the environment' 'make lint   Check source' 'make test   Run offline tests'
setup:
	$(PYTHON) -m venv $(VENV)
	$(BIN)/python -m pip install -r requirements.lock
	$(BIN)/python -m pip install --no-deps -e .
lint:
	$(BIN)/ruff check .
test:
	$(BIN)/python -m pytest -q

.PHONY: data
data:
	$(BIN)/python -m solarwatch.source

.PHONY: ingest
ingest:
	$(BIN)/python -m solarwatch.ingest

.PHONY: audit
audit:
	$(BIN)/python -m solarwatch.quality

.PHONY: pair
pair:
	$(BIN)/python -m solarwatch.pairing

.PHONY: split
split:
	$(BIN)/python -m solarwatch.design

.PHONY: train validate
train:
	$(BIN)/python -m solarwatch.models train
validate:
	$(BIN)/python -m solarwatch.models validate

.PHONY: alerts
alerts:
	$(BIN)/python -m solarwatch.alerts

.PHONY: simulate
simulate:
	$(BIN)/python -m solarwatch.simulation

.PHONY: evaluate
evaluate:
	$(BIN)/python -m solarwatch.evaluate

.PHONY: app
app:
	$(BIN)/streamlit run app/streamlit_app.py --server.address 127.0.0.1

RUN_DIR ?= artifacts/real
DEMO_DIR ?= artifacts/demo
RAW_DIR ?= data/raw/primary

.PHONY: demo pipeline
demo:
	MPLBACKEND=Agg $(BIN)/python -m solarwatch.pipeline --demo --out "$(DEMO_DIR)"
pipeline:
	MPLBACKEND=Agg $(BIN)/python -m solarwatch.pipeline --out "$(RUN_DIR)" --raw "$(RAW_DIR)" $(if $(ARCHIVE),--archive "$(ARCHIVE)")
