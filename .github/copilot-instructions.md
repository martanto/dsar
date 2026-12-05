# Copilot Instructions for `dsar`

## Build, test, and lint commands

This project uses `uv` for environment and task execution.

```bash
# Install dependencies (including dev tools)
uv sync

# Run full test suite
uv run pytest tests/

# Run a single test function
uv run pytest tests/test_core.py::test_process_date_saves_csv

# Run all tests in one test file
uv run pytest tests/test_core.py

# Lint
uv run ruff check .

# Type checking
uv run ty check

# Build package
uv build

# Run example entrypoint
uv run python main.py
```

## High-level architecture

The package is implemented under `src/dsar/` and exported from `src/dsar/__init__.py`.

The core data flow is:

1. `SDS` (`src/dsar/sds.py`) resolves SDS paths in SeisComP layout and loads daily miniSEED as ObsPy `Stream`.
2. `DSAR` (`src/dsar/core.py`) processes each date in the requested range:
   - for each configured frequency band triplet, runs `DSAR.process()` (demean -> highpass -> integrate -> highpass/lowpass),
   - converts traces to amplitude series via `trace_to_series()` (`src/dsar/utilities.py`),
   - resamples and computes ratio columns (`DSAR_{resample}`, `DSAR_6h_median`, `DSAR_24h_median`),
   - writes one CSV per day/station.
3. `PlotDsar` (`src/dsar/plot.py`) loads all daily CSVs for an NSLC + resample, creates `combined_{resample}_{NSLC}.csv`, and plots raw DSAR scatter with rolling median overlays.

Important behavior to keep aligned across files:

- NSLC identifiers are consistently `NETWORK.STATION.LOCATION.CHANNEL` and drive input/output paths.
- Default output structure is:
  - `output/dsar/{NSLC}/{resample}/{NSLC}_{YYYY-MM-DD}.csv`
  - `output/dsar/{NSLC}/combined_{resample}_{NSLC}.csv`
  - `output/figures/dsar/{NSLC}/{NSLC}_{resample}_{start}-{end}.{ext}`
- `DSAR.run()` can be sequential (`n_jobs=1`) or parallel (`n_jobs>1` via `ThreadPoolExecutor`); `_process_date()` is written to avoid shared mutable state during threaded execution.

## Key conventions in this repository

- Frequency bands are always defined as three ordered frequencies `[highpass, bandpass_low, bandpass_high]` and validated through `FrequencyBands`.
- DSAR defaults are domain-specific and expected by tests/docs: `LF=[0.1, 4.5, 8.0]` and `HF=[0.1, 8.0, 16.0]`.
- Tests in `tests/test_core.py` mock `SDS.get()` and use synthetic ObsPy traces; keep tests independent from real SDS data on disk.
- Date boundaries and most API inputs use string format `YYYY-MM-DD`, parsed inside classes (`DSAR`, `PlotDsar`, `SDS`).
- Linting is configured with Ruff in `ruff.toml`, with repo-specific exclusions (notably `tests` and `output*` are excluded from lint runs).
- Type-checking is configured with `ty.toml` and scoped to `src/` (`./src` root).
- Keep active implementation changes in `src/dsar/`; root-level scripts are usage/demo entrypoints.
