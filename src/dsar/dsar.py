"""Load daily SDS waveforms and calculate LF/HF displacement ratios.

Example:
    >>> from dsar import DSAR
    >>> from dsar.config import DsarConfig
"""

import os
from typing import Self, Literal
from datetime import datetime
from functools import cached_property
from dataclasses import replace

import numpy as np
import pandas as pd
from obspy import Trace, Stream, UTCDateTime, read
from joblib import Parallel, delayed, cpu_count, parallel_config

from dsar.utils import (
    ensure_dir,
    to_datetime,
    get_completeness,
    resolve_output_dir,
    validate_date_ranges,
)
from dsar.config import DsarConfig
from dsar.logger import logger
from dsar.constants import LOWER_FREQ_BAND, HIGHER_FREQ_BAND
from dsar.dataclass import JobResult, FrequencyBand, FrequencyBands
from dsar.plot.plot_dsar import PlotDsar


class DSAR:
    """Calculate and persist daily displacement seismic amplitude ratios.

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
    """

    def __init__(
        self,
        station: str,
        channel: str,
        location: str,
        start_date: str,
        end_date: str,
        sds_dir: str,
        channel_type: str = "D",
        network: str = "VG",
        window: str = "10min",
        minimum_completion_ratio: float = 0.5,
        output_dir: str | None = None,
        root_dir: str | None = None,
        overwrite: bool = False,
        n_jobs: int = 1,
        verbose: bool = False,
    ):
        """Configure archive selection, output paths, and processing limits.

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
        """
        self.station = station.upper()
        self.channel = channel.upper()
        self.location = location.upper()
        self.network = network.upper()
        self.channel_type = channel_type.upper()
        self.window = window.lower()
        self.sds_dir = sds_dir
        self.overwrite = overwrite
        self.n_jobs = self._resolve_n_jobs(n_jobs)
        self.verbose = verbose

        self.nslc = f"{self.network}.{self.station}.{self.location}.{self.channel}"

        if not os.path.exists(self.sds_dir):
            logger.error(f"SDS dir {sds_dir} does not exist.")

        self.start_date_str = start_date
        self.end_date_str = end_date
        self.start_date, self.end_date, self.n_days = validate_date_ranges(
            start_date, end_date
        )

        self.dates: pd.DatetimeIndex = pd.date_range(
            start=self.start_date, end=self.end_date
        )

        if not 0 <= minimum_completion_ratio <= 1:
            raise ValueError("minimum_completion_ratio must be between 0 and 1.")

        self.minimum_completion_ratio = minimum_completion_ratio
        self.root_dir = root_dir
        self.output_dir = os.path.abspath(
            resolve_output_dir(output_dir, root_dir, "output")
        )
        self.station_dir = os.path.join(self.output_dir, self.nslc)
        self.filtered_dir: str = os.path.join(
            self.station_dir, f"not-filtered_{self.window}"
        )
        self.daily_dir: str = os.path.join(self.filtered_dir, "daily")

        self.files: list[str] = []
        self.missing_files: list[str] = []
        self.df = pd.DataFrame(
            columns=["values"],
            index=pd.DatetimeIndex([], name="datetime"),
            dtype=float,
        )
        self.output_file: str | None = None

        self.lower_freq_band = replace(LOWER_FREQ_BAND)
        self.higher_freq_band = replace(HIGHER_FREQ_BAND)
        logger.info(
            f"Running {self.nslc} using {self.n_jobs} jobs. "
            f"From SDS: {self.sds_dir} using {self.window} window."
        )

    @property
    def config(self) -> DsarConfig:
        """An independent snapshot of constructor settings and both bands.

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
        """
        config = DsarConfig(
            station=self.station,
            channel=self.channel,
            location=self.location,
            sds_dir=self.sds_dir,
            start_date=self.start_date_str,
            end_date=self.end_date_str,
            channel_type=self.channel_type,
            network=self.network,
            window=self.window,
            lower_freq_band=replace(self.lower_freq_band),
            higher_freq_band=replace(self.higher_freq_band),
            minimum_completion_ratio=self.minimum_completion_ratio,
            output_dir=self.output_dir,
            root_dir=self.root_dir,
            overwrite=self.overwrite,
            n_jobs=self.n_jobs,
            verbose=self.verbose,
        )

        return config

    @classmethod
    def from_config(cls, config: DsarConfig | str | os.PathLike[str]) -> Self:
        """Restore a processor and copy both configured frequency bands.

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
        """
        if isinstance(config, (str, os.PathLike)):
            config = DsarConfig.load(os.fspath(config))
        processor = cls(**config.to_init_kwargs())
        processor.lower_freq_band = replace(config.lower_freq_band)
        processor.higher_freq_band = replace(config.higher_freq_band)
        return processor

    @staticmethod
    def _resolve_n_jobs(n_jobs: int) -> int:
        """Resolve joblib worker counts while reserving two available CPUs.

        Args:
            n_jobs (int): Nonzero worker request using joblib conventions.

        Returns:
            int: Effective worker count, with a minimum of one.

        Raises:
            ValueError: If ``n_jobs`` is zero.
        """
        if n_jobs == 0:
            raise ValueError("n_jobs must be nonzero.")

        available_cpus = cpu_count()
        max_jobs = max(1, available_cpus - 2)
        requested_jobs = max(1, available_cpus + 1 + n_jobs) if n_jobs < 0 else n_jobs
        if requested_jobs > max_jobs:
            logger.warning(
                f"Requested {requested_jobs} jobs; limiting to {max_jobs} "
                f"for {available_cpus} available CPUs."
            )

        return min(requested_jobs, max_jobs)

    def set_lower_freq_band(
        self,
        highpass_freq: float,
        bandpass_lower_freq: float,
        bandpass_higher_freq: float,
        corners: int = 4,
    ) -> None:
        """Set the numerator's highpass and lowpass filter cutoffs.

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
        """
        self.lower_freq_band = FrequencyBand(
            highpass_freq=highpass_freq,
            bandpass_lower_freq=bandpass_lower_freq,
            bandpass_higher_freq=bandpass_higher_freq,
            corners=corners,
        )

    def set_higher_freq_band(
        self,
        highpass_freq: float,
        bandpass_lower_freq: float,
        bandpass_higher_freq: float,
        corners: int = 4,
    ) -> None:
        """Set the denominator's highpass and lowpass filter cutoffs.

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
        """
        self.higher_freq_band = FrequencyBand(
            highpass_freq=highpass_freq,
            bandpass_lower_freq=bandpass_lower_freq,
            bandpass_higher_freq=bandpass_higher_freq,
            corners=corners,
        )

    def _calculate_displacement(self, stream: Stream) -> list[pd.Series]:
        """Compute windowed displacement amplitudes without filling gaps.

        Each contiguous segment is filtered independently; the source stream
        is preserved. Median absolute amplitudes are rounded to three decimals
        before the ratio is calculated.

        Args:
            stream (Stream): One merged trace with optional masked samples.

        Returns:
            list[pd.Series]: LF and HF amplitude series in that order, or an
                empty list when no unmasked segments exist.
        """
        data: list[pd.Series] = []

        freq_bands = FrequencyBands(
            lower_band=self.lower_freq_band, higher_band=self.higher_freq_band
        )

        for freq_band in [freq_bands.lower_band, freq_bands.higher_band]:
            segments = stream.copy().split()

            if not segments:
                continue

            segments.detrend("demean")
            segments.filter(
                "highpass",
                freq=freq_band.highpass_freq,
                corners=freq_band.corners,
                zerophase=False,
            )
            segments.integrate()
            # Preserve the original DSAR response with separate filters.
            segments.filter(
                "highpass",
                freq=freq_band.bandpass_lower_freq,
                corners=freq_band.corners,
                zerophase=False,
            )
            segments.filter(
                "lowpass",
                freq=freq_band.bandpass_higher_freq,
                corners=freq_band.corners,
                zerophase=False,
            )

            trace = stream[0].copy()
            filtered_data = np.ma.masked_all(trace.stats.npts, dtype=float)

            for segment in segments:
                offset = round(
                    (segment.stats.starttime - trace.stats.starttime)
                    * trace.stats.sampling_rate
                )
                filtered_data[offset : offset + segment.stats.npts] = segment.data

            trace.data = filtered_data
            series = self.to_series(trace).resample(self.window).median().round(3)

            data.append(series)

        return data

    def calculate(
        self,
        date: str | datetime,
        output_file: str | None = None,
    ) -> pd.DataFrame:
        """Calculate one UTC archive day's ratio and optionally save a CSV.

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
        """
        date = to_datetime(date).replace(hour=0, minute=0, second=0, microsecond=0)
        date_str = date.strftime("%Y-%m-%d")

        stream = self._get_stream(date)

        if len(stream) == 0:
            return pd.DataFrame()

        completeness = get_completeness(stream[0])
        if completeness < self.minimum_completion_ratio:
            logger.warning(
                f"{date_str} :: Skip.  Data completion ({completeness:.1%}) less than {self.minimum_completion_ratio:.1%}"
            )
            return pd.DataFrame()

        data = self._calculate_displacement(stream)

        if len(data) == 0:
            logger.warning(f"{date_str} :: No valid segments after filtering.")
            return pd.DataFrame()

        if len(data) != 2:
            logger.warning(
                f"{date_str} :: Expected 2 frequency bands, got {len(data)}."
            )
            return pd.DataFrame()

        series = (data[0] / data[1]).round(3)
        df = series.to_frame(name="values").sort_index()
        df = df.dropna()
        df = df.loc[~df.index.duplicated(), :]

        # Pass if df has no data to process (all columns are NaN).
        if df.empty or df.isna().all().all():
            if self.verbose:
                logger.info(f"{date_str} :: DF is empty. CSV not save.")
            return pd.DataFrame()

        if output_file:
            df.to_csv(output_file, float_format="%.3f")
            logger.info(f"{date_str} :: Saved to {output_file}")

        return df

    @staticmethod
    def to_series(trace: Trace) -> pd.Series:
        """Convert waveform samples to demeaned absolute amplitudes.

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
        """
        data = np.ma.asarray(trace.data, dtype=float).filled(np.nan)
        valid = np.isfinite(data)
        values = np.full(data.shape, np.nan)
        if valid.any():
            values[valid] = np.abs(data[valid] - data[valid].mean())

        index_time = pd.DatetimeIndex(
            trace.stats.starttime.datetime
            + pd.to_timedelta(np.arange(trace.stats.npts) * trace.stats.delta, unit="s")
        )

        _series = pd.Series(
            data=values,
            index=index_time,
            name="values",
            dtype=float,
        )

        _series.index.name = "datetime"

        return _series

    @cached_property
    def jobs(self) -> list[tuple[int, pd.Timestamp]]:
        """The cached zero-based job indices and inclusive archive dates.

        Returns:
            list[tuple[int, pd.Timestamp]]: Job index and UTC archive date pairs.

        Example:
            Given a configured ``processor``:

            >>> jobs = processor.jobs  # doctest: +SKIP
        """
        return [(job_index, date) for job_index, date in enumerate(self.dates)]

    def _run_job(
        self,
        job_index: int,
        date: datetime,
    ) -> JobResult:
        """Load a cached daily ratio or calculate and save one archive day.

        Args:
            job_index (int): Index used in progress messages.
            date (datetime): UTC archive day to process.

        Returns:
            JobResult: Daily ratios and saved/reused CSV path, a missing
            input path, or neither when the data does not qualify for output.
        """
        date_str = date.strftime("%Y-%m-%d")
        daily_file = os.path.join(self.daily_dir, f"{date_str}.csv")

        if self.verbose:
            logger.info(f"Running Jobs ID: {job_index}. Date: {date_str}")

        can_skip = not self.overwrite and os.path.exists(daily_file)

        if can_skip:
            if self.verbose:
                logger.info(f"{date_str} :: File Exists: {daily_file}")
            df = pd.read_csv(
                daily_file, index_col="datetime", parse_dates=["datetime"]
            ).round(3)
            df.index = pd.DatetimeIndex(df.index).as_unit("ns")
            if "values" in df.columns:
                return JobResult(
                    output_file=daily_file, dataframe=df.loc[:, ["values"]]
                )

        filepath = self._get_filepath(date)
        if not os.path.exists(filepath):
            logger.warning(f"{date_str} :: miniSEED file not found: {filepath}")
            return JobResult(missing_file=filepath)

        df = self.calculate(date, daily_file)

        if df.empty:
            return JobResult()

        return JobResult(output_file=daily_file, dataframe=df)

    def _get_filepath(self, date: datetime) -> str:
        """Construct an SDS path using year and zero-padded Julian day.

        Args:
            date (datetime): Date for which to construct the filepath.

        Returns:
            str: Input path anchored to ``sds_dir``; existence is not checked.
        """
        year = date.year
        julian_day = date.strftime("%j")  # Day of year as zero-padded decimal (001-366)

        # Construct SDS directory structure
        data_dir = os.path.join(
            self.sds_dir,
            str(year),
            self.network,
            self.station,
            f"{self.channel}.{self.channel_type}",
        )

        # Construct filename
        filename = f"{self.nslc}.{self.channel_type}.{year}.{julian_day}"
        filepath = os.path.join(data_dir, filename)

        return filepath

    def _get_stream(self, date: datetime) -> Stream:
        """Read, trim, and merge one day while preserving missing samples.

        Samples at the next midnight are excluded. Gaps and conflicting
        overlaps remain masked; non-finite samples are masked before merging.

        Args:
            date (datetime): UTC archive day to load.

        Returns:
            Stream: Source traces, or an empty stream when the file is missing
                or cannot be read, or contains no samples for this day.

        Raises:
            ValueError: If traces cannot form one channel with a consistent
                sampling rate.
        """
        date_str = date.strftime("%Y-%m-%d")

        filepath = self._get_filepath(date)

        if not os.path.exists(filepath):
            logger.warning(f"{date_str} :: miniSEED file not found: {filepath}")
            return Stream()

        try:
            stream = read(filepath)
        except Exception as e:
            logger.error(f"{date_str} :: Cannot read {filepath}. error: {e}")
            return Stream()

        day_start = UTCDateTime(date)
        day_end = day_start + 86400
        stream.trim(starttime=day_start, endtime=day_end, nearest_sample=False)
        for trace in stream:
            if trace.stats.npts and trace.stats.endtime >= day_end:
                trace.data = trace.data[:-1]
            trace.data = np.ma.masked_invalid(np.ma.asarray(trace.data, dtype=float))
        stream = Stream([trace for trace in stream if trace.stats.npts])

        if not stream:
            logger.warning(f"{date_str} :: No samples found in {filepath} for this day")
            return stream

        n_traces = len(stream)
        if n_traces > 1:
            stream.merge(method=0, fill_value=None)
            if self.verbose:
                logger.info(f"{date_str} :: {n_traces} traces merged.")

        if len(stream) != 1:
            raise ValueError("Expected one channel with a consistent sampling rate.")

        return stream

    def run(self) -> Self:
        """Process the inclusive archive dates and save combined ratios.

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
        """

        directory_name = (
            f"{self.lower_freq_band.bandpass_lower_freq}-{self.lower_freq_band.bandpass_higher_freq}"
            f"_{self.higher_freq_band.bandpass_lower_freq}-{self.higher_freq_band.bandpass_higher_freq}Hz"
            f"_{self.window}"
        )

        self.filtered_dir = os.path.join(self.station_dir, directory_name)

        self.daily_dir = os.path.join(self.filtered_dir, "daily")
        ensure_dir(self.daily_dir)

        self.n_jobs = self._resolve_n_jobs(self.n_jobs)

        # Avoid serializing the previous combined result with every bound method.
        self.df = pd.DataFrame(
            columns=["values"],
            index=pd.DatetimeIndex([], name="datetime"),
            dtype=float,
        )
        self.output_file = None
        self.files = []
        self.missing_files = []

        results: list[JobResult] = []
        if self.n_jobs == 1:
            results = [self._run_job(*job) for job in self.jobs]
        else:
            if self.verbose:
                logger.info(f"Running on {self.n_jobs} job(s)")

            with parallel_config(backend="loky", inner_max_num_threads=1):
                results = Parallel(n_jobs=self.n_jobs)(
                    delayed(self._run_job)(*job) for job in self.jobs
                )

        frames: list[pd.DataFrame] = []
        for result in results:
            if result.output_file is not None:
                self.files.append(result.output_file)
            if result.missing_file is not None:
                self.missing_files.append(result.missing_file)
            if result.dataframe is not None and not result.dataframe.empty:
                frames.append(result.dataframe)

        if frames:
            # Concatenate once to avoid repeatedly copying a growing table.
            self.df = pd.concat(frames)
            self.df = self.df.rename(columns={"values": "mean"}).sort_index()

        output_file = os.path.join(
            self.filtered_dir,
            f"{self.nslc}_{self.start_date:%Y-%m-%d}_{self.end_date:%Y-%m-%d}.csv",
        )

        self.df.to_csv(output_file)
        logger.info(f"Combined statistics saved to {output_file}")

        self.output_file = output_file

        self.config.save(
            os.path.join(self.filtered_dir, "config.yaml"),
        )

        return self

    def plot(
        self,
        title: str | None = None,
        width: float = 12.0,
        height: float = 3.0,
        median_hour: str = "6h",
        median_hour_color: str = "tab:red",
        median_day: str = "1d",
        median_day_color: str = "tab:blue",
        x_days_interval: int = 2,
        x_label_fontsize: int = 6,
        x_label_rotation: int = -15,
        y_min: float = 0,
        y_max: float | None = None,
        y_label_fontsize: int = 6,
        marker_symbol: str = "o",
        marker_size: int = 2,
        marker_color: str = "black",
        marker_alpha: float = 0.1,
        legend_n_cols: int = 4,
        legend_fontsize: int = 6,
        legend_frameon: bool = False,
        eruption_dates: list[str] | None = None,
        show: bool = True,
        save: bool = True,
        dpi: int = 300,
        file_type: Literal["pdf", "png"] = "png",
    ) -> PlotDsar:
        if self.df.empty:
            raise ValueError("Please run run() first.")

        plot_rsam = PlotDsar(
            df=self.df,
            verbose=self.verbose,
        ).set_config(
            title=(
                title
                if title
                else f"RSAM | {self.nslc} | {self.start_date_str} - {self.end_date_str}"
            ),
            width=width,
            height=height,
            median_hour=median_hour,
            median_hour_color=median_hour_color,
            median_day=median_day,
            median_day_color=median_day_color,
            x_days_interval=x_days_interval,
            x_label_fontsize=x_label_fontsize,
            x_label_rotation=x_label_rotation,
            y_min=y_min,
            y_max=y_max,
            y_label_fontsize=y_label_fontsize,
            marker_symbol=marker_symbol,
            marker_size=marker_size,
            marker_color=marker_color,
            marker_alpha=marker_alpha,
            legend_n_cols=legend_n_cols,
            legend_fontsize=legend_fontsize,
            legend_frameon=legend_frameon,
        )

        if eruption_dates and len(eruption_dates) > 0:
            plot_rsam.add_eruptions(eruption_dates)

        plot_rsam.plot()

        if save:
            plot_rsam.save(
                output_dir=self.filtered_dir,
                filename=f"{self.nslc}_{self.start_date:%Y-%m-%d}_{self.end_date:%Y-%m-%d}",
                dpi=dpi,
                file_type=file_type,
            )

        if show:
            plot_rsam.show()

        return plot_rsam
