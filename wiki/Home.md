# dsar documentation

[![Version](https://img.shields.io/pypi/v/dsar?label=version)](https://pypi.org/project/dsar/)
[![Python](https://img.shields.io/pypi/pyversions/dsar?label=python)](https://pypi.org/project/dsar/)
[![License](https://img.shields.io/pypi/l/dsar?label=license)](https://pypi.org/project/dsar/)
[![Status](https://img.shields.io/badge/status-active%20development-orange)](https://github.com/martanto/dsar)
[![Downloads](https://static.pepy.tech/personalized-badge/dsar?period=total&units=INTERNATIONAL_SYSTEM&left_color=BLUE&right_color=GREEN&left_text=downloads)](https://pepy.tech/projects/dsar)

Python package for computing Displacement Seismic Amplitude Ratio (DSAR) from miniSEED
seismic data stored in SeisComP Data Structure (SDS) archives. DSAR is used in volcanology
as a long-term precursor for detecting changes in seismic attenuation related to volcanic
unrest.

## Requirements

- Python 3.11 or newer.
- A miniSEED archive arranged in the SDS directory structure described below.
- [uv](https://docs.astral.sh/uv/getting-started/installation/) (recommended) or pip
  to install DSAR and its dependencies, including ObsPy, NumPy, pandas, and joblib.

## Installation

### With uv

Add DSAR to an existing uv project:

```bash
uv add dsar
```

### With pip

In your Python virtual environment:

```bash
pip install dsar
```

### From source

Clone the repository and install from `main`:

```bash
git clone --branch main https://github.com/martanto/dsar.git
cd dsar
uv sync
```

Alternatively, install the checkout into your Python virtual environment with pip:

```bash
pip install .
```

## Upgrading

Upgrade in your active Python environment:

```bash
pip install --upgrade dsar
```

For a uv project, update the dependency and lockfile:

```bash
uv add --upgrade dsar
uv run dsar --version
```

If an existing version constraint prevents the desired upgrade, adjust that
constraint in `pyproject.toml` first.

See the [wiki](https://github.com/martanto/dsar/wiki) for the
[API reference](https://github.com/martanto/dsar/wiki/API-Reference) and
[CLI reference](https://github.com/martanto/dsar/wiki/CLI-Reference).

## Quick start

Calculate from the command line:

```bash
uv run dsar calculate --nslc VG.OJN..EHZ --start-date 2025-01-01 --end-date 2025-01-31 --sds-dir "D:\Data\OJN" --n-jobs 4 --verbose
```

`--nslc` supplies network, station, location, and channel. Use `VG.OJN..EHZ`
for an empty location or `VG.OJN.00.EHZ` for location `00`. Dates include both
endpoints. `--sds-dir` points to the directory containing the archive's years.

Optional settings match the Python API defaults: `--channel-type D`,
`--window 10min`, `--minimum-completion-ratio 0.5`, and `--n-jobs 1`.
Use `--output-dir` and `--root-dir` to control output paths, `--overwrite` to
recalculate cached days, and `--verbose` for additional logs. Run
`uv run dsar calculate --help` for all options.

Override the post-integration frequency cutoffs with `--lower-bands 2,4`
and `--higher-bands 4,16` (Hz). Each option accepts two positive, increasing
numbers separated by a comma and can be used independently. Defaults are
`4.5,8.0` and `8.0,16.0`; the pre-integration highpass remains 0.1 Hz with
four filter corners. Custom bands are included in output paths and `config.yaml`.

Calculate today or an inclusive range ending today:

```bash
uv run calculate today --nslc VG.OJN..EHZ --sds-dir "D:\Data\OJN"
uv run calculate previous --days 3 --nslc VG.OJN..EHZ --sds-dir "D:\Data\OJN" --lower-bands 2,4 --higher-bands 4,16
```

`today` delegates to `previous --days 1`. Both use the machine's local calendar
date and accept the same processing options as `dsar calculate`, except
`--start-date` and `--end-date`. `previous` requires a positive integer `--days`:
on December 4, `--days 3` processes December 2, 3, and 4. Ranges crossing months,
years, and leap days follow calendar dates. Values reaching before January 1,
year 1 are rejected. Use `uv run calculate today --help` or
`uv run calculate previous --help` for options.

### Python API

Save this as `calculate_dsar.py`, replacing `sds_dir` with your archive root and
selecting the network, station, location, channel, and dates available there:

```python
from pathlib import Path

from dsar import DSAR


def main():
    processor = DSAR(
        network="VG",
        station="OJN",
        location="00",
        channel="EHZ",
        start_date="2025-01-01",
        end_date="2025-01-31",
        sds_dir="/path/to/sds",
        output_dir="output",
        window="10min",
        n_jobs=1,
    )
    processor.run()

    print(processor.df.head())
    print("Combined CSV:", processor.output_file)
    print("Saved configuration:", Path(processor.filtered_dir) / "config.yaml")


if __name__ == "__main__":
    main()
```

Run it in your uv project or source checkout:

```bash
uv run calculate_dsar.py
```

With a pip installation, run `python calculate_dsar.py` in the environment where
DSAR is installed. Keep the `if __name__ == "__main__"` guard when using multiple
workers, especially on Windows.

The date range includes both endpoints. `window` sets the pandas resampling
interval; its default is `"10min"`. `run()` writes daily CSVs, a combined CSV, and
`config.yaml` beneath the output root, grouped by NSLC identifier, frequency bands,
and window. Existing daily CSVs are reused unless `overwrite=True`.

To rerun using a saved configuration, replace the processor construction in
`main()` with:

```python
processor = DSAR.from_config("/path/to/output/band-and-window/config.yaml")
processor.run()
```

This restores the processing settings and both frequency bands. It also accepts
a `Path` or a `DsarConfig` object.

## Worker count

Set `n_jobs` when constructing `DSAR`. Each job processes one archive day.

| Value                           | Behavior                                                                             |
| ------------------------------- | ------------------------------------------------------------------------------------ |
| `1` (default)                   | Process days sequentially.                                                           |
| A positive integer, such as `4` | Request that many worker processes.                                                  |
| `-1`                            | Request all CPUs available to joblib, subject to the cap below.                      |
| `-2`, `-3`, etc.                | Request the available CPU count minus one, minus two, etc., subject to the same cap. |
| `0`                             | Invalid; raises `ValueError`.                                                        |

DSAR caps the effective worker count at `max(1, available_cpus - 2)`, using joblib's
available CPU count. For example, on eight available CPUs, `n_jobs=8` or `n_jobs=-1`
uses six workers. On two or fewer available CPUs, processing uses one worker.
Inspect `processor.n_jobs` for the effective count.

## SDS directory

Set `sds_dir` to the directory **containing the year directories**. DSAR expects
one daily miniSEED file at each path:

```text
<sds_dir>/<YEAR>/<NETWORK>/<STATION>/<CHANNEL>.<TYPE>/
    <NETWORK>.<STATION>.<LOCATION>.<CHANNEL>.<TYPE>.<YEAR>.<DAY>
```

`DAY` is the three-digit day of year (`001`–`366`), and `TYPE` defaults to `D`
(`channel_type="D"`). For the quick-start selection, the archive could contain:

```text
/path/to/sds/
└── 2025/
    └── VG/
        └── OJN/
            └── EHZ.D/
                ├── VG.OJN.00.EHZ.D.2025.001
                ├── VG.OJN.00.EHZ.D.2025.002
                └── ...
```

For an empty location code, pass `location=""`; the filename then contains two
consecutive dots, for example `VG.OJN..EHZ.D.2025.001`. Network, station, location,
and channel codes are converted to uppercase, so archive names should match.
On Windows, an archive root can be written as `sds_dir=r"D:\Data\SDS"`.

## Processing and outputs

DSAR calculates LF/HF displacement ratios using separate causal filters.
Default bands are 4.5�8 Hz and 8�16 Hz, with a 0.1 Hz highpass before
integration and four corners. Gaps remain missing. Finite samples, including
zeros, determine daily completeness; days below 0.5 are skipped by default.
Window medians and ratios are rounded to three decimals. Infinite ratios remain.
CSV output has a `datetime` index (naive UTC) and one `values` column.
No instrument response is removed. Daily caches are reused unless overwritten.

## Plotting

See [Plotting APIs](API-Reference#plotting) for `DSAR.plot()`, the standalone
`PlotDsar` workflow, appearance settings, export options, and current availability.
