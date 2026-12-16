# Reproduce the frozen study

Run on CPU with Python 3.13.2 and the checked-in dependency lock. The study was developed on macOS arm64. CI uses a generated fixture with Python 3.13 on Ubuntu. Installation requires access to the package index. Once installed and supplied an original archive, the full pipeline runs locally.

In a clean checkout, point the importer to the Mendeley V1 **Download All** file or its exact original inner ZIP. The ZIP stays in the ignored raw directory and a local manifest records its digest and retrieval time.

```sh
make setup PYTHON=python3.13
make lint test
make data ARCHIVE="/path/to/Solar Dataset.zip"
make pipeline
make verify
make app
```

If the raw archive is already cached, `make data` validates and reuses it. If no archive is present the configured public download route is used. An interrupted attempt leaves validated cached files usable. A retry downloads an incomplete file again.

The pipeline refuses to overwrite an existing holdout. To reproduce it again, choose a fresh location:

```sh
make pipeline RUN_DIR=artifacts/replay
make verify RUN_DIR=artifacts/replay
```

The verifier compares 15 JSON and CSV evidence artefacts with the committed snapshot. It requires exact identities, partitions, counts and missing-value patterns, and allows an absolute and relative tolerance of `1e-9` for floating-point values. Runtime is recorded but excluded from equality. Plot and screenshot binaries are excluded because fonts and raster rendering can vary. The seed, source digest and validation-based selection are locked. The test replay is a verification run with unchanged configuration and no tuning.

Use `make demo` for a completely offline synthetic run after installing the environment. The generated files are marked DEMO and are stored under `artifacts/demo/`. For a second demo, set `DEMO_DIR` to a fresh output path.

The project is prepared for GitHub. Remote name, visibility and publication are owner decisions. The starter [release procedure](../PLAN.md#day-14--reproduce-and-release) applies once publication is authorized.
