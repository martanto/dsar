# API reference

Use the tables below to find functions, typed arguments, defaults, and return
values. **Required** means the caller must provide a value. `Self` means the
same class as the receiver. Dates use `YYYY-MM-DD` unless stated otherwise.

- [DSAR processor](#dsar-processor)
- [Configuration](#configuration)
- [Plotting](#plotting)
- [Data classes](#data-classes)
- [Utilities](#utilities)
- [Logging](#logging)

## DSAR processor

```python
from dsar import DSAR
```

### Functions

| Function / property | Arguments (type = default) | Short description | Returns |
| --- | --- | --- | --- |
| `DSAR()` | See [constructor arguments](#constructor-arguments). | Configure archive selection, output paths, and processing limits. | `DSAR` |
| `DSAR.config` (property) | None | An independent snapshot of constructor settings and both bands. | `DsarConfig` |
| `DSAR.from_config()` | `config: DsarConfig \| str \| os.PathLike[str]` = `Required` | Restore a processor and copy both configured frequency bands. | `Self` |
| `DSAR.set_lower_freq_band()` | `highpass_freq: float` = `Required`<br>`bandpass_lower_freq: float` = `Required`<br>`bandpass_higher_freq: float` = `Required`<br>`corners: int` = `4` | Set the numerator's highpass and lowpass filter cutoffs. | `None` |
| `DSAR.set_higher_freq_band()` | `highpass_freq: float` = `Required`<br>`bandpass_lower_freq: float` = `Required`<br>`bandpass_higher_freq: float` = `Required`<br>`corners: int` = `4` | Set the denominator's highpass and lowpass filter cutoffs. | `None` |
| `DSAR.calculate()` | `date: str \| datetime` = `Required`<br>`output_file: str \| None` = `None` | Calculate one UTC archive day's ratio and optionally save a CSV. | `pd.DataFrame` |
| `DSAR.to_series()` | `trace: Trace` = `Required` | Convert waveform samples to demeaned absolute amplitudes. | `pd.Series` |
| `DSAR.jobs` (property) | None | The cached zero-based job indices and inclusive archive dates. | `list[tuple[int, pd.Timestamp]]` |
| `DSAR.run()` | None | Process the inclusive archive dates and save combined ratios. | `Self` |
| `DSAR.plot()` | See [plot arguments](#plot-arguments) and [export options](#dsarplot-export-options). | Create a DSAR chart, optionally save it, and return the plotter. | `PlotDsar` |

### Constructor arguments

| Argument | Type | Default | Short description |
| --- | --- | --- | --- |
| `station` | `str` | Required | Station code. |
| `channel` | `str` | Required | Channel code. |
| `location` | `str` | Required | Location code, including an empty location. |
| `start_date` | `str` | Required | First archive day in `YYYY-MM-DD` format. |
| `end_date` | `str` | Required | Last archive day in `YYYY-MM-DD` format, inclusive. |
| `sds_dir` | `str` | Required | SDS archive root; a missing path is logged. |
| `channel_type` | `str` | `'D'` | SDS data type; defaults to `"D"`. |
| `network` | `str` | `'VG'` | Network code; defaults to `"VG"`. |
| `window` | `str` | `'10min'` | Resampling interval; defaults to `"10min"`. |
| `minimum_completion_ratio` | `float` | `0.5` | Required daily sample fraction in [0, 1]; defaults to 0.5. |
| `output_dir` | `str \| None` | `None` | Output root; defaults to `output` beneath `root_dir` or the working directory. |
| `root_dir` | `str \| None` | `None` | Anchor for relative output paths; defaults to the working directory. |
| `overwrite` | `bool` | `False` | Recalculate cached daily CSVs; defaults to `False`. |
| `n_jobs` | `int` | `1` | Nonzero joblib-style worker request; defaults to one and is capped to reserve two CPUs. |
| `verbose` | `bool` | `False` | Log extra progress; defaults to `False`. |

### Processing results

| Attribute | Type | Short description |
| --- | --- | --- |
| `df` | `pd.DataFrame` | Combined results after `run()`; current plotting implementation renames `values` to `mean`. |
| `files` | `list[str]` | Saved or reused daily CSV paths from the latest run. |
| `missing_files` | `list[str]` | Missing waveform paths from the latest run. |
| `output_file` | `str \| None` | Combined CSV path after a successful run. |
| `filtered_dir` | `str` | Band and window specific output directory. |
| `n_jobs` | `int` | Effective workers after reserving two available CPUs. |

`calculate()` returns daily `values`; `run()` produces combined `mean` in the
current source. Both use a timezone-naive UTC `datetime` index. Existing daily
CSV files are reused unless `overwrite=True`. Ratios are rounded to three
decimals, NaN rows are dropped, and infinite ratios remain.

The numerator defaults to 4.5–8 Hz and denominator to 8–16 Hz. Each band uses
0.1 Hz highpass, integration, then separate highpass and lowpass filters with
four corners and causal response. No instrument response is removed.

### How to use the processor

Replace the archive path and dates with available local data. Keep the main
guard when using worker processes, especially on Windows.

```python
from dsar import DSAR


def main():
    processor = DSAR(
        station="OJN", channel="EHZ", location="",
        start_date="2025-01-01", end_date="2025-01-31",
        sds_dir="/path/to/sds", n_jobs=1,
    )
    processor.set_lower_freq_band(0.1, 4.5, 8.0, corners=4)
    processor.run()
    print(processor.output_file)
    print(processor.df.head())


if __name__ == "__main__":
    main()
```

## Configuration

```python
from dsar.config import BaseConfig, DsarConfig
```

`DsarConfig` holds the constructor settings above, both frequency bands,
`version`, and `saved_at`. Omitted fields use defaults; unknown keys are ignored.

### BaseConfig

| Function | Arguments (type = default) | Short description | Returns |
| --- | --- | --- | --- |
| `BaseConfig.to_dict()` | None | Serialize every field, including nested frequency-band dataclasses. | `dict[str, Any]` |
| `BaseConfig.to_init_kwargs()` | None | Return configuration fields without persistence metadata. | `dict[str, Any]` |
| `BaseConfig.from_dict()` | `data: dict[str, Any]` = `Required` | Construct a configuration from recognized field names. | `Self` |

### DsarConfig

| Function | Arguments (type = default) | Short description | Returns |
| --- | --- | --- | --- |
| `DsarConfig.to_init_kwargs()` | None | Return DSAR constructor arguments without metadata or band fields. | `dict[str, Any]` |
| `DsarConfig.save()` | `path: str` = `Required`<br>`fmt: Literal['yaml', 'json'] \| None` = `None` | Save settings and both bands, creating missing parent directories. | `str` |
| `DsarConfig.load()` | `path: str` = `Required` | Load constructor settings and frequency bands from YAML or JSON. | `Self` |

### Configuration fields

`DsarConfig` inherits the metadata fields from `BaseConfig`. Constructor
field meanings match the processor arguments above; a blank date or archive
path is a persistence default and should be populated before processing.

| Argument / field | Type | Default |
| --- | --- | --- |
| `version` | `str` | `Installed package version` |
| `saved_at` | `str` | `Current local ISO timestamp` |
| `station` | `str` | `''` |
| `channel` | `str` | `''` |
| `location` | `str` | `''` |
| `sds_dir` | `str` | `''` |
| `start_date` | `str` | `''` |
| `end_date` | `str` | `''` |
| `channel_type` | `str` | `'D'` |
| `network` | `str` | `'VG'` |
| `window` | `str` | `'10min'` |
| `lower_freq_band` | `FrequencyBand` | `FrequencyBand(0.1, 4.5, 8.0, 4)` |
| `higher_freq_band` | `FrequencyBand` | `FrequencyBand(0.1, 8.0, 16.0, 4)` |
| `minimum_completion_ratio` | `float` | `0.5` |
| `output_dir` | `str \| None` | `None` |
| `root_dir` | `str \| None` | `None` |
| `overwrite` | `bool` | `False` |
| `n_jobs` | `int` | `1` |
| `verbose` | `bool` | `False` |

### How to save and restore settings

```python
from dsar import DSAR
from dsar.config import DsarConfig

config = DsarConfig(
    station="OJN", channel="EHZ", location="", sds_dir="/path/to/sds",
    start_date="2025-01-01", end_date="2025-01-31",
)
config.save("output/config.yaml")
processor = DSAR.from_config("output/config.yaml")
# processor.run()  # Process when the archive is available.
```

`save()` creates parent directories and refreshes the local save timestamp.
Use `.yaml`, `.yml`, or `.json`; an explicit `fmt` must match the suffix.
`DSAR.from_config()` restores independent copies of both frequency bands.

## Plotting

```python
from dsar.plot.plot_dsar import PlotDsar
```

Use a nonempty dataframe with a sorted, timezone-naive `DatetimeIndex` and a
numeric `mean` column. For daily or older output containing `values`, rename it
with `df.rename(columns={"values": "mean"})`. Both centered rolling medians
are display overlays and do not change calculated DSAR ratios.

### PlotDsar functions

| Function | Arguments (type = default) | Short description | Returns |
| --- | --- | --- | --- |
| `PlotDsar()` | `df: pd.DataFrame` = `Required`<br>`start_date: str \| None` = `None`<br>`end_date: str \| None` = `None`<br>`overwrite: bool` = `True`<br>`verbose: bool` = `False` | Store dataframe and initialize default plot configuration. | `PlotDsar` |
| `PlotDsar.from_csv()` | `csv_file: str \| os.PathLike[str]` = `Required`<br>`start_date: str \| None` = `None`<br>`end_date: str \| None` = `None`<br>`overwrite: bool` = `True`<br>`verbose: bool` = `False` | Load DSAR statistics from CSV and initialize a plotter. | `Self` |
| `PlotDsar.add_eruptions()` | `dates: list[str]` = `Required` | Append eruption markers that fall within the selected data range. | `Self` |
| `PlotDsar.set_config()` | See [plot arguments](#plot-arguments). | Replace figure appearance settings and return this plotter. | `Self` |
| `PlotDsar.plot()` | None | Build scatter points, centered rolling medians, and eruption markers. | `Self` |
| `PlotDsar.save()` | `output_dir: str \| None` = `None`<br>`filename: str \| None` = `None`<br>`dpi: int` = `300`<br>`file_type: Literal['pdf', 'png']` = `'png'` | Save the latest figure, replacing an existing destination file. | `str` |
| `PlotDsar.show()` | None | Return the latest figure for display by the caller. | `plt.Figure` |

### Plot arguments

Shared appearance settings for `PlotDsar.set_config()` and `DSAR.plot()`.
`set_config()` replaces the whole configuration; omitted values reset.

| Argument | Type | Default | Short description |
| --- | --- | --- | --- |
| `title` | `str \| None` | `None` | Title, or `None` for `"DSAR"`. |
| `width` | `float` | `12.0` | Figure width in inches; defaults to `12`. |
| `height` | `float` | `3.0` | Figure height in inches; defaults to `3`. |
| `median_hour` | `str` | `'6h'` | Centered hourly median interval accepted by pandas rolling windows; defaults to `"6h"`. |
| `median_hour_color` | `str` | `'tab:red'` | Hourly median line color; defaults to `"tab:red"`. |
| `median_day` | `str` | `'1d'` | Centered daily median interval accepted by pandas rolling windows; defaults to `"1d"`. |
| `median_day_color` | `str` | `'tab:blue'` | Daily median line color; defaults to `"tab:blue"`. |
| `x_days_interval` | `int` | `2` | Days between major ticks; defaults to `2`. |
| `x_label_fontsize` | `int` | `6` | Date tick size in points; defaults to `6`. |
| `x_label_rotation` | `int` | `-15` | Date rotation in degrees; defaults to `-15`. |
| `y_min` | `float` | `0` | Lower amplitude limit; defaults to `0`. |
| `y_max` | `float \| None` | `None` | Upper limit, or 1.05 times the maximum mean. |
| `y_label_fontsize` | `int` | `6` | Y-axis title and tick text size in points; defaults to `6`. |
| `marker_symbol` | `str` | `'o'` | Scatter symbol; defaults to `"o"`. |
| `marker_size` | `int` | `2` | Scatter area in points squared; defaults to `2`. |
| `marker_color` | `str` | `'black'` | Scatter color; defaults to `"black"`. |
| `marker_alpha` | `float` | `0.1` | Scatter opacity; defaults to `0.1`. |
| `legend_n_cols` | `int` | `4` | Legend columns; defaults to `4`. |
| `legend_fontsize` | `int` | `6` | Legend text size in points; defaults to `6`. |
| `legend_frameon` | `bool` | `False` | Draw legend frame; defaults to `False`. |

### DSAR.plot export options

`DSAR.plot()` accepts the appearance settings above plus the following options.
Call `run()` first; an empty `df` raises `ValueError`.

| Argument | Type | Default | Short description |
| --- | --- | --- | --- |
| `eruption_dates` | `list[str] \| None` | `None` | Eruption dates; out-of-range markers are skipped. |
| `show` | `bool` | `True` | Retrieve the figure after rendering; does not open a window. |
| `save` | `bool` | `True` | Save beneath processor.filtered_dir using NSLC and date endpoints. |
| `dpi` | `int` | `300` | Saved image resolution. |
| `file_type` | `Literal['pdf', 'png']` | `'png'` | PNG or PDF output. |

### How to plot and export

```python
import pandas as pd
from dsar.plot.plot_dsar import PlotDsar

frame = pd.DataFrame(
    {"mean": [1.2, 1.4, 1.1, 1.6]},
    index=pd.date_range("2025-01-01", periods=4, freq="10min"),
)
plotter = PlotDsar(frame).set_config(title="OJN DSAR", median_hour="12h")
plotter.add_eruptions(["2025-01-01"])
plotter.plot()
path = plotter.save(output_dir="output/figures", filename="OJN_DSAR")
figure = plotter.show()
```

For a completed processor run:

```python
plotter = processor.plot(title="OJN DSAR", save=True, show=False)
figure = plotter.show()
```

| Behavior | Details |
| --- | --- |
| Figure lifecycle | `plot()` returns the plotter; `show()` returns its Matplotlib figure. Call `plot()` before `save()` or `show()`. |
| Default export | `output/figures/DSAR_{first_date}_{last_date}.png`, relative to the working directory. |
| Existing exports | `save()` replaces existing files; the stored `overwrite` flag currently does not prevent this. |
| Date bounds | Constructor bounds are stored, but `plot()` does not call the slicing helper. Slice the dataframe explicitly. |
| Current labels | Scatter legend is fixed at `10min`; the y-axis label is `Count`. Supply an explicit title to the processor wrapper, whose fallback starts with `RSAM`. |
| Axis limits | Default upper limit is 1.05 times maximum `mean`; use finite positive data or set limits explicitly. |

### Plot configuration dataclasses

Import from `dsar.dataclass.config_plot`. Assign a `ConfigPlot` instance to
`plotter.config`, or use `set_config()` to build it. Nested defaults are
independent per instance.

#### Marker

| Argument / field | Type | Default | Short description |
| --- | --- | --- | --- |
| `symbol` | `str` | `'o'` | Matplotlib marker symbol; defaults to `"o"`. |
| `size` | `int` | `2` | Scatter marker area in points squared; defaults to `2`. |
| `color` | `str` | `'black'` | Matplotlib color; defaults to `"black"`. |
| `alpha` | `float` | `0.1` | Opacity from zero to one; defaults to `0.1`. |

#### Legend

| Argument / field | Type | Default | Short description |
| --- | --- | --- | --- |
| `n_cols` | `int` | `4` | Number of legend columns; defaults to `4`. |
| `fontsize` | `int` | `6` | Text size in points; defaults to `6`. |
| `frameon` | `bool` | `False` | Whether to draw the frame; defaults to `False`. |

#### XAxis

| Argument / field | Type | Default | Short description |
| --- | --- | --- | --- |
| `days_interval` | `int` | `2` | Days between major date ticks; defaults to `2`. |
| `label_fontsize` | `int` | `6` | Date tick text size in points; defaults to `6`. |
| `label_rotation` | `int` | `-15` | Date tick rotation in degrees; defaults to `-15`. |

#### YAxis

| Argument / field | Type | Default | Short description |
| --- | --- | --- | --- |
| `min` | `float` | `0` | Lower amplitude limit; defaults to `0`. |
| `max` | `float \| None` | `None` | Upper limit, or 1.05 times the maximum mean. |
| `label_fontsize` | `int` | `6` | Axis title and tick text size in points; defaults to `6`. |

#### RollingWindowHour

| Argument / field | Type | Default | Short description |
| --- | --- | --- | --- |
| `hour` | `str` | `'6h'` | Pandas time-based rolling interval; defaults to `"6h"`. |
| `color` | `str` | `'tab:red'` | Matplotlib line color; defaults to `"tab:red"`. |

#### RollingWindowDay

| Argument / field | Type | Default | Short description |
| --- | --- | --- | --- |
| `day` | `str` | `'1d'` | Pandas time-based rolling interval; defaults to `"1d"`. |
| `color` | `str` | `'tab:blue'` | Matplotlib line color; defaults to `"tab:blue"`. |

#### RollingWindow

| Argument / field | Type | Default | Short description |
| --- | --- | --- | --- |
| `median_hour` | `RollingWindowHour` | `RollingWindowHour()` | Hourly interval and line color, created independently per instance with a `"6h"` default interval. |
| `median_day` | `RollingWindowDay` | `RollingWindowDay()` | Daily interval and line color, created independently per instance with a `"1d"` default interval. |

#### ConfigPlot

| Argument / field | Type | Default | Short description |
| --- | --- | --- | --- |
| `title` | `str \| None` | `None` | Figure title, or `None` for `"DSAR"`. |
| `width` | `float` | `12.0` | Figure width in inches; defaults to `12`. |
| `height` | `float` | `3.0` | Figure height in inches; defaults to `3`. |
| `rolling_window` | `RollingWindow` | `RollingWindow()` | Intervals and colors for the two centered median lines, defaulting to `"6h"` and `"1d"`. |
| `x_axis` | `XAxis` | `XAxis()` | Date tick settings, created independently per instance. |
| `y_axis` | `YAxis` | `YAxis()` | Amplitude limits and text size, created independently per instance. |
| `marker` | `Marker` | `Marker()` | Scatter appearance, created independently per instance. |
| `legend` | `Legend` | `Legend()` | Legend appearance, created independently per instance. |

## Data classes

Import these from `dsar.dataclass`.

### FrequencyBand

| Argument / field | Type | Default | Short description |
| --- | --- | --- | --- |
| `highpass_freq` | `float` | Required | Highpass cutoff in Hz before integration. |
| `bandpass_lower_freq` | `float` | Required | Highpass cutoff in Hz after integration. |
| `bandpass_higher_freq` | `float` | Required | Lowpass cutoff in Hz after integration. |
| `corners` | `int` | `4` | Filter order for each filter, defaulting to four. |

### FrequencyBands

| Argument / field | Type | Default | Short description |
| --- | --- | --- | --- |
| `lower_band` | `FrequencyBand` | Required | Numerator displacement filter settings. |
| `higher_band` | `FrequencyBand` | Required | Denominator displacement filter settings. |

### JobResult

| Argument / field | Type | Default | Short description |
| --- | --- | --- | --- |
| `output_file` | `str \| None` | `None` | Saved or reused daily CSV path, if available. |
| `missing_file` | `str \| None` | `None` | Missing input waveform path, if applicable. |
| `dataframe` | `pd.DataFrame \| None` | `None` | Daily `values` indexed by UTC `datetime`, or `None` when no result qualifies. |

## Utilities

Import from `dsar.utils`.

| Function | Arguments (type = default) | Short description | Returns |
| --- | --- | --- | --- |
| `ensure_dir()` | `path: str` = `Required` | Create a directory and its parents, leaving an empty path unchanged. | `str` |
| `to_datetime()` | `date: str \| datetime` = `Required`<br>`variable_name: str \| None` = `None` | Parse an archive date or preserve an existing datetime. | `datetime` |
| `sort_dates()` | `dates: list[str] \| list[datetime]` = `Required`<br>`as_datetime: bool` = `False` | Sort dates chronologically and select string or datetime output. | `list[str] \| list[datetime]` |
| `normalize_dates()` | `start_date: str \| datetime` = `Required`<br>`end_date: str \| datetime` = `Required` | Set date endpoints to daily boundary times and format their dates. | `tuple[datetime, datetime, str, str]` |
| `validate_date_ranges()` | `start_date: str \| datetime` = `Required`<br>`end_date: str \| datetime` = `Required` | Validate ordered date endpoints, allowing a single archive day. | `tuple[datetime, datetime, int]` |
| `resolve_output_dir()` | `output_dir: str \| None` = `Required`<br>`root_dir: str \| None` = `Required`<br>`default_subpath: str` = `Required` | Resolve an output path against a root or the working directory. | `str` |
| `slugify()` | `text: str` = `Required`<br>`hyphen: str` = `'-'` | Convert text to a lowercase ASCII slug using a chosen separator. | `str` |
| `get_completeness()` | `stream_or_trace: Stream \| Trace` = `Required` | Measure finite, unmasked samples as a fraction of one full UTC day. | `float` |

## Logging

Import from `dsar.logger`. Set `DISABLE_LOGGING=1` before importing to avoid
creating handlers and the default `logs` directory.

| Function | Arguments (type = default) | Short description | Returns |
| --- | --- | --- | --- |
| `get_logger()` | None | Return the shared logger with the current DSAR handlers. | `loguru.Logger` |
| `set_log_level()` | `level: str` = `Required` | Update the console level and rebuild handlers when logging is enabled. | `None` |
| `set_log_directory()` | `log_dir: str` = `Required` | Store an absolute file-log directory and rebuild enabled handlers. | `None` |
| `disable_logging()` | None | Remove shared handlers and set `DISABLE_LOGGING=1` for child processes. | `None` |
| `enable_logging()` | None | Enable saved handlers and clear the inherited disable flag. | `None` |
