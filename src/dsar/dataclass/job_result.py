"""Daily output paths and DSAR data collected from worker processes.

Example:
    >>> result = JobResult(missing_file="archive/missing.mseed")
    >>> result.dataframe is None
    True
"""

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class JobResult:
    """Store the outcome of processing one archive day.

    Field assignments are frozen; a contained dataframe remains mutable.

    Attributes:
        output_file (str | None): Saved or reused daily CSV path, if available.
        missing_file (str | None): Missing input waveform path, if applicable.
        dataframe (pd.DataFrame | None): Daily ``values`` indexed by UTC
            ``datetime``, or ``None`` when no result qualifies.

    Example:
        >>> result = JobResult(missing_file="data/missing.mseed")
    """

    output_file: str | None = None
    missing_file: str | None = None
    dataframe: pd.DataFrame | None = None
