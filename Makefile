VENV ?= .venv
PYTHON ?= python3
BIN = $(VENV)/bin

.PHONY: help setup lint test
help:
	@printf '%s\n' 'make setup     Create the locked Python environment' \
		'make lint      Check source' 'make test      Run the offline suite' \
		'make data      Acquire or verify the real-data cache' \
		'make demo      Run the offline synthetic fixture' \
		'make pipeline  Rebuild the frozen real-data study' \
		'make app       Serve the read-only dashboard on loopback' \
		'make verify    Compare a fresh run with the committed evidence'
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
	$(BIN)/python -m solarwatch.source --raw "$(RAW_DIR)" $(if $(ARCHIVE),--archive "$(ARCHIVE)")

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

.PHONY: verify
verify:
	$(BIN)/python scripts/verify_reproduction.py "$(RUN_DIR)/reports"

.PHONY: physics
physics:
	$(BIN)/python -m solarwatch.physics

.PHONY: external
external:
	$(BIN)/python -m solarwatch.external $(if $(ARCHIVE),--archive "$(ARCHIVE)")

.PHONY: dashboard-data report
dashboard-data:
	$(BIN)/python scripts/export_dashboard.py
report:
	$(BIN)/python scripts/build_research_pdf.py
