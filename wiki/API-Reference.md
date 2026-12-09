# API reference

Import the processor with `from dsar import DSAR`. Only `DSAR` is exported
through the package public export list. Examples requiring an archive use
placeholder paths; replace these with your local SDS archive.

## dsar/__init__.py

## dsar/config.py

### BaseConfig

Store version and timestamp metadata for configuration snapshots.

Attributes:
    version (str): Installed package version, or ``"0.0.0"`` if unavailable.
    saved_at (str): Local ISO creation timestamp, refreshed when saved.

Example:
    >>> metadata = BaseConfig().to_dict()

#### BaseConfig.to_dict

```python
to_dict(self)
```

Serialize every field, including nested frequency-band dataclasses.

Uses ``dataclasses.asdict`` to recursively serialize all fields.

Returns:
    dict[str, Any]: A dictionary of recursively serialized field values.

Example:
    >>> DsarConfig(station="OJN").to_dict()["station"]
    'OJN'

#### BaseConfig.to_init_kwargs

```python
to_init_kwargs(self)
```

Return configuration fields without persistence metadata.

Remove persistence metadata while retaining configuration fields.

Returns:
    dict[str, Any]: Serialized fields minus persistence metadata.

Example:
    >>> "version" in BaseConfig().to_init_kwargs()
    False

#### BaseConfig.from_dict

```python
from_dict(cls, data: dict[str, Any])
```

Construct a configuration from recognized field names.

Unknown keys are ignored, and omitted fields keep their defaults.
``DsarConfig`` also reconstructs nested frequency-band dictionaries.

Args:
    data (dict[str, Any]): Dictionary of field names to values.

Returns:
    Self: A new instance populated from *data*.

Example:
    >>> DsarConfig.from_dict({"station": "OJN"}).station
    'OJN'

### DsarConfig

Persist constructor settings and both displacement filter definitions.

Loading supplies defaults for omitted fields without checking archive
existence or date ranges. ``DSAR.from_config()`` constructs the processor
and applies the saved frequency bands.

Attributes:
    version (str): Installed package version stored in this snapshot.
    saved_at (str): Local ISO creation or latest save timestamp.
    station (str): Station code.
    channel (str): Channel code.
    location (str): Location code.
    sds_dir (str): SDS archive root.
    start_date (str): Inclusive first archive date in ``YYYY-MM-DD`` format.
    end_date (str): Inclusive last archive date in ``YYYY-MM-DD`` format.
    channel_type (str): SDS data type, defaulting to ``"D"``.
    network (str): Network code, defaulting to ``"VG"``.
    window (str): Resampling interval, defaulting to ``"10min"``.
    lower_freq_band (FrequencyBand): Numerator filter definition.
    higher_freq_band (FrequencyBand): Denominator filter definition.
    minimum_completion_ratio (float): Required daily sample fraction.
    output_dir (str | None): Optional output root.
    root_dir (str | None): Optional anchor for relative output paths.
    overwrite (bool): Whether to recalculate existing daily CSVs.
    n_jobs (int): Worker request passed to the processor.
    verbose (bool): Whether to enable extra processing messages.

Example:
    >>> config = DsarConfig(station="OJN", window="1min")
    >>> config.lower_freq_band.corners
    4

#### DsarConfig.to_init_kwargs

```python
to_init_kwargs(self)
```

Return DSAR constructor arguments without metadata or band fields.

Use ``DSAR.from_config()`` to restore both the constructor arguments
and the frequency-band settings.

Returns:
    dict[str, Any]: Keyword arguments accepted by ``DSAR.__init__``.

Example:
    >>> config = DsarConfig(station="OJN")
    >>> config.to_init_kwargs()["station"]
    'OJN'

#### DsarConfig.save

```python
save(self, path: str, fmt: Literal['yaml', 'json'] | None=None)
```

Save settings and both bands, creating missing parent directories.

Refresh ``saved_at`` using local time and infer YAML or JSON from
the destination suffix. An existing file is overwritten.

Args:
    path (str): Destination with a ``.yaml``, ``.yml``, or ``.json`` suffix.
    fmt (Literal["yaml", "json"] | None, optional): Explicit format,
        which must match the extension; defaults to inferring it.

Returns:
    str: Destination path.

Raises:
    ValueError: If the extension or explicit format is incompatible.
    OSError: If the destination cannot be created or written.

Example:
    >>> from tempfile import TemporaryDirectory
    >>> with TemporaryDirectory() as directory:
    ...     path = DsarConfig(station="OJN").save(
    ...         os.path.join(directory, "config.json")
    ...     )
    ...     DsarConfig.load(path).station
    'OJN'

#### DsarConfig.load

```python
load(cls, path: str)
```

Load constructor settings and frequency bands from YAML or JSON.

Infer the format from the suffix, ignore unknown fields, and use
defaults for omitted fields. Empty YAML yields a default configuration.

Args:
    path (str): Source file path (``.yaml``/``.yml`` or ``.json``).

Returns:
    Self: Configuration with reconstructed frequency-band dataclasses.

Raises:
    FileNotFoundError: If *path* does not exist.
    ValueError: If the extension is unsupported, JSON is invalid, or
        decoded content is not a mapping.
    yaml.YAMLError: If the YAML content is invalid.
    OSError: If the source file cannot be read.

Example:
    >>> from tempfile import TemporaryDirectory
    >>> with TemporaryDirectory() as directory:
    ...     path = DsarConfig(window="1min").save(
    ...         os.path.join(directory, "config.yaml")
    ...     )
    ...     DsarConfig.load(path).window
    '1min'

## dsar/constants.py

## dsar/dataclass/__init__.py

## dsar/dataclass/freq_band.py

### FrequencyBand

Define one highpass-integration-highpass-lowpass filter chain.

Attributes:
    highpass_freq (float): Highpass cutoff in Hz before integration.
    bandpass_lower_freq (float): Highpass cutoff in Hz after integration.
    bandpass_higher_freq (float): Lowpass cutoff in Hz after integration.
    corners (int): Filter order for each filter, defaulting to four.

Raises:
    ValueError: If a cutoff is negative, the upper cutoff is not greater
        than the lower cutoff, or ``corners`` is not positive.

Example:
    >>> band = FrequencyBand(0.1, 4.5, 8.0, corners=2)
    >>> band.bandpass_higher_freq
    8.0

### FrequencyBands

Pair the numerator and denominator frequency-band definitions.

Attributes:
    lower_band (FrequencyBand): Numerator displacement filter settings.
    higher_band (FrequencyBand): Denominator displacement filter settings.

Example:
    >>> bands = FrequencyBands(
    ...     FrequencyBand(0.1, 4.5, 8.0), FrequencyBand(0.1, 8.0, 16.0)
    ... )
    >>> bands.lower_band.bandpass_higher_freq
    8.0

## dsar/dataclass/job_result.py

### JobResult

Store the outcome of processing one archive day.

Field assignments are frozen; a contained dataframe remains mutable.

Attributes:
    output_file (str | None): Saved or reused daily CSV path, if available.
    missing_file (str | None): Missing input waveform path, if applicable.
    dataframe (pd.DataFrame | None): Daily ``values`` indexed by UTC
        ``datetime``, or ``None`` when no result qualifies.

Example:
    >>> result = JobResult(missing_file="data/missing.mseed")

## dsar/dsar.py

### DSAR

Calculate and persist daily displacement seismic amplitude ratios.

Each frequency band is demeaned, highpass filtered, integrated, then
highpass and lowpass filtered separately. Windowed median absolute
displacement amplitudes form the numerator and denominator of DSAR.

Attributes:
    station (str): Uppercase station code.
    channel (str): Uppercase channel code.
    location (str): Uppercase location code; may be empty.
    network (str): Uppercase network code.
    channel_type (str): SDS data type, normally ``"D"``.
    nslc (str): Network, station, location, and channel identifier.
    sds_dir (str): Root of the SDS archive.
    window (str): Pandas resampling interval, defaulting to ``"10min"``.
    start_date_str (str): Supplied first archive date.
    end_date_str (str): Supplied last archive date.
    start_date (datetime): Parsed first archive date.
    end_date (datetime): Parsed last archive date.
    n_days (int): Elapsed days between the endpoints, excluding one endpoint.
    dates (pd.DatetimeIndex): Inclusive archive dates to process.
    minimum_completion_ratio (float): Required fraction of a full day's
        finite, unmasked samples, defaulting to 0.5.
    root_dir (str | None): Anchor for relative output paths.
    output_dir (str): Resolved absolute output root.
    station_dir (str): Station-specific output directory.
    filtered_dir (str): Output directory selected by ``run()``.
    daily_dir (str): Directory for daily CSVs.
    lower_freq_band (FrequencyBand): Numerator filter settings.
    higher_freq_band (FrequencyBand): Denominator filter settings.
    overwrite (bool): Whether existing daily CSVs are recalculated.
    n_jobs (int): Effective worker count, reserving two available CPUs.
    verbose (bool): Whether to log additional progress details.
    df (pd.DataFrame): Combined ``values`` with a UTC ``datetime`` index.
    files (list[str]): Daily output paths from the most recent run.
    missing_files (list[str]): Missing input paths from the most recent run.
    output_file (str | None): Combined CSV path after ``run()`` succeeds.

Example:
    >>> from tempfile import TemporaryDirectory
    >>> with TemporaryDirectory() as archive:
    ...     processor = DSAR(
    ...         station="OJN", channel="EHZ", location="00",
    ...         start_date="2025-01-01", end_date="2025-01-02",
    ...         sds_dir=archive,
    ...     )
    ...     processor.window
    '10min'

#### DSAR.__init__

```python
__init__(self, station: str, channel: str, location: str, start_date: str, end_date: str, sds_dir: str, channel_type: str='D', network: str='VG', window: str='10min', minimum_completion_ratio: float=0.5, output_dir: str | None=None, root_dir: str | None=None, overwrite: bool=False, n_jobs: int=1, verbose: bool=False)
```

Configure archive selection, output paths, and processing limits.

Args:
    station (str): Station code.
    channel (str): Channel code.
    location (str): Location code, including an empty location.
    start_date (str): First archive day in ``YYYY-MM-DD`` format.
    end_date (str): Last archive day in ``YYYY-MM-DD`` format, inclusive.
    sds_dir (str): SDS archive root; a missing path is logged.
    channel_type (str, optional): SDS data type; defaults to ``"D"``.
    network (str, optional): Network code; defaults to ``"VG"``.
    window (str, optional): Resampling interval; defaults to ``"10min"``.
    minimum_completion_ratio (float, optional): Required daily sample
        fraction in [0, 1]; defaults to 0.5.
    output_dir (str | None, optional): Output root; defaults to
        ``output`` beneath ``root_dir`` or the working directory.
    root_dir (str | None, optional): Anchor for relative output paths;
        defaults to the working directory.
    overwrite (bool, optional): Recalculate cached daily CSVs;
        defaults to ``False``.
    n_jobs (int, optional): Nonzero joblib-style worker request;
        defaults to one and is capped to reserve two CPUs.
    verbose (bool, optional): Log extra progress; defaults to ``False``.

Raises:
    ValueError: If dates are invalid or reversed, the completion ratio
        is outside [0, 1], or ``n_jobs`` is zero.

#### DSAR.config

```python
config(self)
```

An independent snapshot of constructor settings and both bands.

Returns:
    DsarConfig: Serializable settings for ``DSAR.from_config()``.

Example:
    >>> from tempfile import TemporaryDirectory
    >>> with TemporaryDirectory() as archive:
    ...     config = DsarConfig(sds_dir=archive, station="OJN",
    ...                         channel="EHZ", location="00",
    ...                         start_date="2025-01-01", end_date="2025-01-01")
    ...     DSAR.from_config(config).config.station
    'OJN'

#### DSAR.from_config

```python
from_config(cls, config: DsarConfig | str | os.PathLike[str])
```

Restore a processor and copy both configured frequency bands.

Args:
    config (DsarConfig | str | os.PathLike[str]): Constructor settings
        and band definitions, or a YAML/JSON configuration file path,
        such as ``config.yaml`` saved by ``run()``.

Returns:
    Self: A processor with independent copies of the frequency bands.

Example:
    >>> from tempfile import TemporaryDirectory
    >>> with TemporaryDirectory() as archive:
    ...     config = DsarConfig(sds_dir=archive, station="OJN",
    ...                         channel="EHZ", location="00",
    ...                         start_date="2025-01-01", end_date="2025-01-01")
    ...     DSAR.from_config(config).lower_freq_band.corners
    4

#### DSAR.set_lower_freq_band

```python
set_lower_freq_band(self, highpass_freq: float, bandpass_lower_freq: float, bandpass_higher_freq: float, corners: int=4)
```

Set the numerator's highpass and lowpass filter cutoffs.

Args:
    highpass_freq (float): Highpass cutoff in Hz before integration.
    bandpass_lower_freq (float): Highpass cutoff in Hz after integration.
    bandpass_higher_freq (float): Lowpass cutoff in Hz after integration.
    corners (int, optional): Order of each filter; defaults to four.

Raises:
    ValueError: If the frequency-band parameters fail validation.

Example:
    Given a configured ``processor``:

    >>> processor.set_lower_freq_band(0.1, 4.5, 8.0)  # doctest: +SKIP

#### DSAR.set_higher_freq_band

```python
set_higher_freq_band(self, highpass_freq: float, bandpass_lower_freq: float, bandpass_higher_freq: float, corners: int=4)
```

Set the denominator's highpass and lowpass filter cutoffs.

Args:
    highpass_freq (float): Highpass cutoff in Hz before integration.
    bandpass_lower_freq (float): Highpass cutoff in Hz after integration.
    bandpass_higher_freq (float): Lowpass cutoff in Hz after integration.
    corners (int, optional): Order of each filter; defaults to four.

Raises:
    ValueError: If the frequency-band parameters fail validation.

Example:
    Given a configured ``processor``:

    >>> processor.set_higher_freq_band(0.1, 8.0, 16.0)  # doctest: +SKIP

#### DSAR.calculate

```python
calculate(self, date: str | datetime, output_file: str | None=None)
```

Calculate one UTC archive day's ratio and optionally save a CSV.

Divide LF by HF median displacement amplitude per ``window`` and
remove NaN rows and duplicate timestamps. Infinite ratios are not
removed. This method does not update combined-run bookkeeping.

Args:
    date (str | datetime): Archive date, normalized to midnight.
    output_file (str | None, optional): Daily CSV destination with an
        existing parent directory; defaults to returning data only.

Returns:
    pd.DataFrame: ``values`` indexed by timezone-naive UTC ``datetime``;
        empty when input is missing, insufficient, or yields no ratios.
        CSV values use three decimal places when saved.

Raises:
    ValueError: If the archive date is invalid or input traces cannot
        form one channel with a consistent sampling rate.
    OSError: If the requested CSV destination cannot be written.

Example:
    Given a processor configured for an existing SDS archive:

    >>> daily = processor.calculate("2025-01-01")  # doctest: +SKIP

#### DSAR.to_series

```python
to_series(trace: Trace)
```

Convert waveform samples to demeaned absolute amplitudes.

The source trace is preserved. Masks and non-finite values become NaN
and do not contribute to the mean or subsequent window statistics.

Args:
    trace (Trace): Input waveform, which is not modified.

Returns:
    pd.Series: Absolute samples in input units, indexed by timezone-naive
    UTC sample times; no instrument calibration is performed.

Example:
    >>> trace = Trace(data=np.array([-2.0, 2.0, -2.0, 2.0]))
    >>> DSAR.to_series(trace).tolist()
    [2.0, 2.0, 2.0, 2.0]

#### DSAR.jobs

```python
jobs(self)
```

The cached zero-based job indices and inclusive archive dates.

Returns:
    list[tuple[int, pd.Timestamp]]: Job index and UTC archive date pairs.

Example:
    Given a configured ``processor``:

    >>> jobs = processor.jobs  # doctest: +SKIP

#### DSAR.run

```python
run(self)
```

Process the inclusive archive dates and save combined ratios.

Reuse daily CSVs unless ``overwrite`` is enabled. One worker runs
sequentially; multiple workers use joblib processes. Replace ``df``,
``files``, and ``missing_files`` with this run's results, then write a
combined CSV and ``config.yaml`` under the band-and-window directory.
Combined output is written even when no daily results are available.

Returns:
    Self: This processor with combined data and output bookkeeping.

Raises:
    OSError: If output directories or files cannot be written.
    ValueError: If an archive day's traces cannot be merged or filtered.

Example:
    With a configured processor and an existing SDS archive:

    >>> result = processor.run()  # doctest: +SKIP
    >>> csv_path = result.output_file  # doctest: +SKIP

## dsar/logger.py

### get_logger

Return the shared logger with the current DSAR handlers.

Returns:
    loguru.Logger: The package-wide logger.

Example:
    >>> get_logger() is logger
    True

### set_log_level

Update the console level and rebuild handlers when logging is enabled.

File thresholds remain DEBUG and ERROR. Updating the level does not
enable logging when handlers are disabled.

Args:
    level (str): Case-insensitive Loguru level name.

Raises:
    ValueError: If the level name is unknown; existing settings are preserved.

Example:
    >>> set_log_level("WARNING")

### set_log_directory

Store an absolute file-log directory and rebuild enabled handlers.

Args:
    log_dir (str): Absolute or relative log directory path.

Raises:
    OSError: If enabled file handlers cannot create or open the directory.

Example:
    >>> from tempfile import TemporaryDirectory
    >>> previous_directory = DEFAULT_LOG_DIR
    >>> with TemporaryDirectory() as directory:
    ...     set_log_directory(directory)
    ...     set_log_directory(previous_directory)

### disable_logging

Remove shared handlers and set ``DISABLE_LOGGING=1`` for child processes.

Preserve the configured level and directory for ``enable_logging()``.

Example:
    >>> disable_logging()
    >>> enable_logging()

### enable_logging

Enable saved handlers and clear the inherited disable flag.

Already enabled logging is unchanged.

Example:
    >>> enable_logging()

## dsar/utils.py

### ensure_dir

Create a directory and its parents, leaving an empty path unchanged.

Args:
    path (str): Directory path to create.

Returns:
    str: The supplied path, including an empty string without creating it.

Raises:
    OSError: If a nonempty path cannot be created as a directory.

Example:
    >>> from tempfile import TemporaryDirectory
    >>> with TemporaryDirectory() as directory:
    ...     created = ensure_dir(os.path.join(directory, "results"))
    ...     os.path.isdir(created)
    True

### to_datetime

Parse an archive date or preserve an existing datetime.

Parse strings using ``%Y-%m-%d``. Existing datetimes retain their time,
microseconds, and timezone information.

Args:
    date (str | datetime): Date string in YYYY-MM-DD format or datetime object.
    variable_name (str | None, optional): Variable name for error messages.
        Defaults to None.

Returns:
    datetime: Parsed midnight or the unchanged datetime argument.

Raises:
    ValueError: If date string is not in YYYY-MM-DD format.

Example:
    >>> to_datetime("2025-03-20")
    datetime.datetime(2025, 3, 20, 0, 0)
    >>> to_datetime(datetime(2025, 3, 20))
    datetime.datetime(2025, 3, 20, 0, 0)

### sort_dates



### sort_dates



### sort_dates

Sort dates chronologically and select string or datetime output.

Accepts either ``YYYY-MM-DD`` strings or ``datetime`` objects, converts them
to ``datetime`` for sorting, and returns the sorted list in the requested
format. The return type narrows based on ``as_datetime``: ``list[str]`` when
``False`` (default), ``list[datetime]`` when ``True``.

Args:
    dates (list[str] | list[datetime]): Dates as ``YYYY-MM-DD`` strings or
        ``datetime`` objects.
    as_datetime (bool, optional): If ``True``, returns ``datetime`` objects;
        if ``False``, returns ``YYYY-MM-DD`` strings. Defaults to ``False``.

Returns:
    list[str] | list[datetime]: Sorted dates as ``YYYY-MM-DD`` strings when
    ``as_datetime`` is ``False``, or as ``datetime`` objects when ``True``.

Raises:
    ValueError: If a date string cannot be parsed.

Example:
    >>> sort_dates(["2025-03-20", "2025-01-15", "2025-02-10"])
    ['2025-01-15', '2025-02-10', '2025-03-20']
    >>> sort_dates([datetime(2025, 3, 20), datetime(2025, 1, 15)], as_datetime=True)
    [datetime.datetime(2025, 1, 15, 0, 0), datetime.datetime(2025, 3, 20, 0, 0)]

### normalize_dates

Set date endpoints to daily boundary times and format their dates.

Converts date strings to datetime objects and formats them consistently.
Start date is set to 00:00:00, end date is set to 23:59:59. Returns both
datetime objects and formatted strings without validating their order.
Existing microseconds and timezone information are retained.

Args:
    start_date (str | datetime): Start date in YYYY-MM-DD format or datetime object.
    end_date (str | datetime): End date in YYYY-MM-DD format or datetime object.

Returns:
    tuple[datetime, datetime, str, str]: Tuple containing:
        - start_date (datetime): Start date at 00:00:00.
        - end_date (datetime): End date at 23:59:59.
        - start_date_str (str): Start date formatted as YYYY-MM-DD.
        - end_date_str (str): End date formatted as YYYY-MM-DD.

Example:
    >>> start, end, start_str, end_str = normalize_dates("2025-01-01", "2025-01-31")
    >>> print(start_str, end_str)
    2025-01-01 2025-01-31

### validate_date_ranges

Validate ordered date endpoints, allowing a single archive day.

Converts date strings to datetime objects and validates that start_date
is no later than end_date. Existing datetimes are not normalized to daily
boundaries. The returned duration is elapsed days, not an inclusive count.

Args:
    start_date (str | datetime): Start date in YYYY-MM-DD format or datetime object.
    end_date (str | datetime): End date in YYYY-MM-DD format or datetime object.

Returns:
    tuple[datetime, datetime, int]: Tuple containing:
        - start_date (datetime): Validated start date.
        - end_date (datetime): Validated end date.
        - n_days (int): Total number of days between start and end (end - start).

Raises:
    ValueError: If start_date > end_date.

Example:
    >>> start, end, days = validate_date_ranges("2025-01-01", "2025-01-10")
    >>> print(days)
    9

### resolve_output_dir

Resolve an output path against a root or the working directory.

Resolution rules:
1. Absolute ``output_dir`` → used as-is (``root_dir`` is ignored).
2. Relative ``output_dir`` → joined with ``root_dir`` (or ``os.getcwd()`` if None).
3. ``None`` ``output_dir`` → ``root_dir / default_subpath``.

Args:
    output_dir (str | None): Caller-supplied output directory (absolute, relative, or None).
    root_dir (str | None): Anchor directory for resolving relative paths.
        If None, falls back to ``os.getcwd()``.
    default_subpath (str): Sub-path appended to the anchor when ``output_dir`` is None.

Returns:
    str: Anchored output path; a relative ``root_dir`` stays relative.

Example:
    >>> resolve_output_dir("custom", "project", "output") == os.path.join(
    ...     "project", "custom"
    ... )
    True

### slugify

Convert text to a lowercase ASCII slug using a chosen separator.

Lowercases the input, replaces whitespace and underscores with the chosen
separator, strips non-alphanumeric characters (except the separator), and
collapses consecutive separators into one.

Args:
    text (str): Text to slugify.
    hyphen (str): Separator character to use. Defaults to ``"-"``.

Returns:
    str: Slugified filename-safe string.

Example:
    >>> slugify("Hello World")
    'hello-world'
    >>> slugify("Hello World", hyphen="_")
    'hello_world'
    >>> slugify("  Multiple   Spaces  ")
    'multiple-spaces'

### get_completeness

Measure finite, unmasked samples as a fraction of one full UTC day.

Count finite, unmasked samples, including measured zeros, against a full
24-hour day at the trace's sampling rate. The caller must trim to the day.
Streams are copied and merged without filling gaps; conflicting overlaps
are missing observations. The input waveform is never modified.

Args:
    stream_or_trace (Stream | Trace): ObsPy Stream or Trace object.

Returns:
    float: Valid sample count divided by 86400 times the sampling rate,
        capped at one; zero for an empty stream.

Raises:
    TypeError: If the input is not a Stream or Trace object.
    ValueError: If the stream contains multiple channels or sampling rates.

Example:
    >>> trace = Trace(data=np.zeros(86400))
    >>> trace.stats.sampling_rate = 1.0
    >>> get_completeness(trace)
    1.0

## Plotting

The following APIs describe the plotting implementation in the current working
source. These plotting modules are still uncommitted and may not yet be available
in the published package. Import `PlotDsar` from `dsar.plot.plot_dsar`.

### Quick plotting example

```python
import pandas as pd
from dsar.plot.plot_dsar import PlotDsar

frame = pd.DataFrame(
    {"mean": [1.2, 1.4, 1.1, 1.6]},
    index=pd.date_range("2025-01-01", periods=4, freq="10min"),
)
plotter = PlotDsar(frame).set_config(title="OJN DSAR")
plotter.add_eruptions(["2025-01-01"])
plotter.plot()
path = plotter.save(output_dir="output/figures", filename="OJN_DSAR")
figure = plotter.show()
```

Use a sorted, timezone-naive `DatetimeIndex` and a numeric `mean` column.
For older DSAR output with a `values` column, explicitly rename it with
`frame.rename(columns={"values": "mean"})` before constructing the plotter.
Use nonempty, finite data with a positive maximum for the default y-axis range.

### PlotDsar methods

| Method | Behavior and return value |
| --- | --- |
| `PlotDsar(df, start_date=None, end_date=None, overwrite=True, verbose=False)` | Store the dataframe and initialize independent figure settings. |
| `from_csv(csv_file, start_date=None, end_date=None, overwrite=True, verbose=False)` | Read a CSV, parse its required `datetime` column as the index, and return a plotter. Plotting also requires `mean`. |
| `set_config(...)` | Replace all appearance settings and return this plotter; omitted settings reset to defaults. |
| `add_eruptions(dates)` | Append `YYYY-MM-DD` markers within the dataframe range and return this plotter. Invalid dates raise `ValueError`; out-of-range dates are skipped. |
| `plot()` | Create scatter points, centered rolling medians, and eruption markers; store the Matplotlib figure and return this plotter. |
| `save(output_dir=None, filename=None, dpi=300, file_type="png")` | Save the figure and return its path. Supports PNG and PDF; creates the directory and replaces an existing file. |
| `show()` | Return the stored Matplotlib figure; does not open a display window. |

Call `plot()` before `save()` or `show()`; otherwise they raise `ValueError`.
The default save directory is `output/figures` beneath the working directory;
the default filename is `DSAR_{first_date}_{last_date}` plus the extension.
The `overwrite` flag is stored but currently does not prevent replacement.
The constructor stores date bounds, but `plot()` does not call the private
validation/slicing helper; slice and sort the dataframe yourself before plotting.
The current chart uses a fixed `10min` scatter legend and `Count` y-axis label.

### DSAR.plot

After `processor.run()`, call:

```python
plotter = processor.plot(
    title="OJN DSAR", median_hour="12h", median_day="2d",
    eruption_dates=["2025-01-15"], save=True, show=False,
    file_type="png", dpi=300,
)
figure = plotter.show()
```

This convenience method requires a nonempty `processor.df`, returns `PlotDsar`,
and accepts all appearance settings below. Additional arguments are
`eruption_dates=None`, `show=True`, `save=True`, `dpi=300`, and `file_type="png"`.
Saving uses `processor.filtered_dir` and the filename
`{NSLC}_{START_DATE}_{END_DATE}`. The `show` flag only retrieves the figure.
Pass an explicit title: the current convenience wrapper otherwise builds a title
starting with `RSAM`, while the standalone plotter defaults to `DSAR`.

### Plot arguments

The following defaults are shared by `PlotDsar.set_config()` and `DSAR.plot()`.

| Argument | Default | Meaning |
| --- | --- | --- |
| `title` | `None` | Title (standalone default: DSAR). |
| `width` | `12.0` | Width in inches. |
| `height` | `3.0` | Height in inches. |
| `median_hour` | `'6h'` | Centered hourly median window. |
| `median_hour_color` | `'tab:red'` | Hourly median color. |
| `median_day` | `'1d'` | Centered daily median window. |
| `median_day_color` | `'tab:blue'` | Daily median color. |
| `x_days_interval` | `2` | Days between major date ticks. |
| `x_label_fontsize` | `6` | Date tick font size. |
| `x_label_rotation` | `-15` | Date tick rotation in degrees. |
| `y_min` | `0` | Lower y-axis limit. |
| `y_max` | `None` | Upper limit; None uses 1.05 times maximum mean. |
| `y_label_fontsize` | `6` | Y-axis font size. |
| `marker_symbol` | `'o'` | Scatter marker symbol. |
| `marker_size` | `2` | Scatter area in points squared. |
| `marker_color` | `'black'` | Scatter color. |
| `marker_alpha` | `0.1` | Scatter opacity. |
| `legend_n_cols` | `4` | Legend columns. |
| `legend_fontsize` | `6` | Legend font size. |
| `legend_frameon` | `False` | Draw legend frame. |

### Plot configuration dataclasses

Import these classes from `dsar.dataclass.config_plot`. Each nested default
is created independently. Assign a custom instance to `plotter.config`, or use
`set_config()` to construct the nested configuration.

#### Marker

Configure scatter marker appearance.

Attributes:
    symbol (str): Matplotlib marker symbol; defaults to `"o"`.
    size (int): Scatter marker area in points squared; defaults to `2`.
    color (str): Matplotlib color; defaults to `"black"`.
    alpha (float): Opacity from zero to one; defaults to `0.1`.

Example:
    >>> marker = Marker(color="red", alpha=0.5)

#### Legend

Configure the figure legend.

Attributes:
    n_cols (int): Number of legend columns; defaults to `4`.
    fontsize (int): Text size in points; defaults to `6`.
    frameon (bool): Whether to draw the frame; defaults to `False`.

Example:
    >>> legend = Legend(n_cols=2)

#### XAxis

Configure the x-axis.

Attributes:
    days_interval (int): Days between major date ticks; defaults to `2`.
    label_fontsize (int): Date tick text size in points; defaults to `6`.
    label_rotation (int): Date tick rotation in degrees; defaults to `-15`.

Example:
    >>> x_axis = XAxis(days_interval=1, label_rotation=0)

#### YAxis

Configure the y-axis.

Attributes:
    min (float): Lower amplitude limit; defaults to `0`.
    max (float | None): Upper limit, or 1.05 times the maximum mean.
    label_fontsize (int): Axis title and tick text size in points;
        defaults to `6`.

Example:
    >>> y_axis = YAxis(min=0, max=100)

#### RollingWindowHour

Configure the centered hourly median line.

Attributes:
    hour (str): Pandas time-based rolling interval; defaults to `"6h"`.
    color (str): Matplotlib line color; defaults to `"tab:red"`.

Example:
    >>> rolling_window = RollingWindowHour(hour="12h", color="blue")

#### RollingWindowDay

Configure the centered daily median line.

Attributes:
    day (str): Pandas time-based rolling interval; defaults to `"1d"`.
    color (str): Matplotlib line color; defaults to `"tab:blue"`.

Example:
    >>> rolling_window = RollingWindowDay(day="2d", color="green")

#### RollingWindow

Store independent settings for both centered rolling median lines.

Attributes:
    median_hour (RollingWindowHour): Hourly interval and line color, created
        independently per instance with a `"6h"` default interval.
    median_day (RollingWindowDay): Daily interval and line color, created
        independently per instance with a `"1d"` default interval.

Example:
    >>> rolling_window = RollingWindow(
    ...     median_hour=RollingWindowHour(hour="12h"),
    ...     median_day=RollingWindowDay(day="2d"),
    ... )

#### ConfigPlot

Store DSAR figure settings.

Attributes:
    title (str | None): Figure title, or `None` for `"DSAR"`.
    width (float): Figure width in inches; defaults to `12`.
    height (float): Figure height in inches; defaults to `3`.
    rolling_window (RollingWindow): Intervals and colors for the two centered
        median lines, defaulting to `"6h"` and `"1d"`.
    x_axis (XAxis): Date tick settings, created independently per instance.
    y_axis (YAxis): Amplitude limits and text size, created independently
        per instance.
    marker (Marker): Scatter appearance, created independently per instance.
    legend (Legend): Legend appearance, created independently per instance.

Example:
    >>> config = ConfigPlot(
    ...     title="Station OJN", width=10, y_axis=YAxis(max=100)
    ... )

