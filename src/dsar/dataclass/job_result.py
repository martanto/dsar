"""Represent daily worker results for collection by the parent process."""

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class JobResult:
    """Store immutable daily statistics and paths for parent-process collection.

    Attributes:
        output_file (str | None): Saved or reused daily CSV path, if available.
        missing_file (str | None): Missing input waveform path, if applicable.
        dataframe (pd.DataFrame | None): Daily statistics, if available.

    Example:
        >>> result = JobResult(missing_file="data/missing.mseed")
    """

    output_file: str | None = None
    missing_file: str | None = None
    dataframe: pd.DataFrame | None = None
