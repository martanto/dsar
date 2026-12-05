import os
from typing import Self

import pandas as pd
from joblib import cpu_count

from dsar.utils import resolve_output_dir, validate_date_ranges
from dsar.config import DsarConfig
from dsar.logger import logger
from dsar.constants import METRICS


class DSAR:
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
        metrics: str | list[str] | None = None,
        minimum_completion_ratio: float = 0.5,
        output_dir: str | None = None,
        root_dir: str | None = None,
        overwrite: bool = False,
        n_jobs: int = 1,
        verbose: bool = False,
    ):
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

        if metrics is None:
            metrics = METRICS

        if isinstance(metrics, str):
            metrics = [metrics]

        if not metrics or any(metric not in METRICS for metric in metrics):
            raise ValueError(f"metrics must contain names from {METRICS}.")

        self.metrics = list(dict.fromkeys(metrics))
        if "mean" not in self.metrics:
            logger.warning(
                "RSAM requires 'mean'; 'mean' will be added automatically to metrics."
            )
            self.metrics.append("mean")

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
            columns=self.metrics,
            index=pd.DatetimeIndex([], name="datetime"),
            dtype=float,
        )
        self.output_file: str | None = None

        logger.info(
            f"Running {self.nslc} using {self.n_jobs} jobs. "
            f"From SDS: {self.sds_dir} using {self.window} window."
        )

    @property
    def config(self) -> DsarConfig:
        """A snapshot of the processor's current constructor and filter settings.

        Example:
            >>> restored = DSAR.from_config(processor.config)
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
            metrics=self.metrics.copy(),
            minimum_completion_ratio=self.minimum_completion_ratio,
            output_dir=self.output_dir,
            root_dir=self.root_dir,
            overwrite=self.overwrite,
            n_jobs=self.n_jobs,
            verbose=self.verbose,
        )

        return config

    @staticmethod
    def _resolve_n_jobs(n_jobs: int) -> int:
        """Resolve joblib worker counts while reserving two available CPUs.

        Args:
            n_jobs (int): Nonzero worker request using joblib conventions.

        Returns:
            int: Effective worker count, with a minimum of one.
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

    def run(self) -> Self:
        return self
