# AGENTS.md

This file guides Codex and Claude Code when working in this repository.

## Project Overview

`dsar` computes **Displacement Seismic Amplitude Ratio (DSAR)** from miniSEED waveforms in SeisComP Data Structure (SDS) archives. It is used in volcanology to detect changes in seismic character related to volcanic unrest.

The current package is version 3.0.0, requires Python >=3.11, and uses the `src/dsar/` layout with the `uv_build` PEP 517 backend.

## Development Commands

Always use `uv` for Python dependencies and execution. `uv sync` installs the project and its development dependencies into the project environment.

```bash
# Install/synchronize dependencies
uv sync

# Run all tests, or one test module
uv run pytest tests/
uv run pytest tests/test_displacement.py

# Check lint, formatting, and types
uv run ruff check .
uv run ruff format --check .
uv run ty check

# Build the package
uv build

# Inspect the CLI entry point
uv run dsar --help
uv run dsar --version

# Run the local example after configuring its SDS path and dates
uv run main.py
```

`main.py` contains a machine-specific archive path (`D:\Data\OJN`); it requires real input data. Tests use mocks and synthetic miniSEED files in temporary directories and need no external archive.

Ruff settings live in `ruff.toml` (Python 3.11, 88-character lines, import sorting). Type-checker settings live in `ty.toml`, which excludes tests. Tool caches use `.cache/`; generated data and logs belong in `output/` and `logs/`.

## Architecture and Public API

`from dsar import DSAR` imports `DSAR` from **`src/dsar/dsar.py`**. This is the active implementation; changes to processing belong there.

| Module | Responsibility |
| --- | --- |
| `dsar.py` | Archive paths and I/O, displacement filters, daily ratios, caching, worker execution, combined output |
| `config.py` | `BaseConfig` and `DsarConfig`; YAML/JSON persistence and frequency-band restoration |
| `constants.py` | Default numerator and denominator frequency bands |
| `dataclass/freq_band.py` | `FrequencyBand` settings and validation; `FrequencyBands` pairs both bands |
| `dataclass/job_result.py` | Frozen `JobResult` carrying a daily dataframe, output path, or missing input path |
| `utils.py` | Date validation, output-path resolution, completeness calculation, and directory helpers |
| `logger.py` | Shared Loguru logger with console and rotating file handlers |
| `cli/main.py` | Click entry point registered as `dsar = dsar.cli.main:main` |

Only `DSAR` is exported through the package's `__all__`. Import configuration from `dsar.config` and band/result dataclasses from `dsar.dataclass`. The old separate `SDS` and `PlotDsar` APIs and rolling-median plotting pipeline are absent from the current implementation.

The Click group exposes help, version, and `calculate` in `cli/commands/calculate.py`. Use `dsar calculate --nslc VG.OJN..EHZ --start-date YYYY-MM-DD --end-date YYYY-MM-DD --sds-dir PATH`. Options cover every constructor setting, with network, station, location, and channel supplied through `--nslc`. The standalone `calculate` entry point also provides `today` and `previous --days N` with the same processing options except explicit date endpoints. Both use the local calendar date; `today` delegates to `previous --days 1`, and `--days` includes today.

## Processing Behavior

1. Construct `DSAR` with station, channel, location, start/end dates, and `sds_dir`. Network defaults to `VG`, channel type to `D`, and `window` to `"10min"`. Codes are uppercased, and both date endpoints are included.
2. `_get_filepath()` resolves a daily SDS file. `_get_stream()` reads it with ObsPy, trims to the UTC day, excludes the next midnight, masks non-finite samples, and merges traces without filling gaps or conflicting overlaps. Multiple channels or inconsistent sampling rates raise an error.
3. `calculate()` skips days below `minimum_completion_ratio` (default `0.5`). Completeness counts finite, unmasked samples against a full 24-hour day; measured zeros count as observations.
4. `_calculate_displacement()` processes each contiguous segment independently on a copy: demean, highpass, integrate, then separate highpass and lowpass filters. Preserve this filter sequence and `zerophase=False`; replacing it with a single bandpass changes the response.
5. `to_series()` produces demeaned absolute amplitudes while preserving missing samples as NaN. Each band's median amplitude is resampled by `window` and rounded to three decimals. LF/HF ratios are also rounded to three decimals; NaN rows and duplicate timestamps are removed. Infinite ratios are retained.
6. `run()` reuses existing daily CSVs unless `overwrite=True`, collects `JobResult` objects, concatenates daily frames once, and writes the combined CSV and `config.yaml`. It returns `self` and refreshes `df`, `files`, `missing_files`, and `output_file` for that run. Empty runs still write combined output and configuration.

Dataframes contain a single `values` column indexed by timezone-naive UTC timestamps named `datetime`. No instrument-response calibration is performed. `calculate(date, output_file=None)` can process a single day independently; it does not update combined-run bookkeeping.

### Frequency Bands and Configuration

- LF (numerator): **4.5-8.0 Hz** after integration.
- HF (denominator): **8.0-16.0 Hz** after integration.
- Both use a **0.1 Hz** highpass before integration and **four filter corners**.
- Customize with `set_lower_freq_band()` and `set_higher_freq_band()` using `highpass_freq`, `bandpass_lower_freq`, `bandpass_higher_freq`, and `corners`.
- `processor.config` snapshots settings and both bands as a `DsarConfig`. `DSAR.from_config()` accepts that object or a YAML/JSON path (including `Path`) and restores independent copies of both bands.
- Config serialization includes package version and save timestamp, ignores unknown keys on load, and supplies defaults for omitted fields.

### Parallelism

`n_jobs=1` runs sequentially. Multiple workers use joblib's `loky` process backend with `inner_max_num_threads=1`. Negative values follow joblib conventions (`-1` requests all available CPUs); zero raises `ValueError`. Effective workers are capped at `max(1, joblib.cpu_count() - 2)` to reserve two CPUs. Keep executable scripts under an `if __name__ == "__main__":` guard, especially on Windows.

## Input and Output Paths

`sds_dir` contains the year directories. Expected input:

```text
{sds_dir}/{YEAR}/{NETWORK}/{STATION}/{CHANNEL}.{TYPE}/
    {NSLC}.{TYPE}.{YEAR}.{DAY_OF_YEAR:03d}
```

`NSLC` is `{NETWORK}.{STATION}.{LOCATION}.{CHANNEL}`; an empty location retains the two consecutive dots in the filename.

Default output for the standard frequency bands and window:

```text
output/{NSLC}/4.5-8.0_8.0-16.0Hz_10min/
    daily/{YYYY-MM-DD}.csv
    {NSLC}_{START_DATE}_{END_DATE}.csv
    config.yaml
```

The band-directory name derives from both bands' post-integration cutoffs and `window`. Relative `output_dir` paths resolve against `root_dir` or the current working directory; absolute output paths are used directly.

Importing `dsar.logger` configures console and daily file logs under `logs/`. Set `DISABLE_LOGGING=1` before import to disable handlers and log-directory creation. Runtime helpers can change the log level/directory or toggle logging.

## Tests

- `tests/test_core.py`: band validation, ratios, empty/incomplete data, run bookkeeping, worker limits, leap-day SDS paths, and missing-sample handling.
- `tests/test_displacement.py`: filter-response regression, input preservation, gaps, synthetic miniSEED processing with sequential and process workers, cached daily reuse, window-specific output paths, and config round trips.

For processing changes, preserve separate-filter response, masked gaps, UTC day boundaries, daily cache behavior, three-decimal results, and configuration restoration. Validate waveform changes with `test_displacement.py` as well as the core tests.
