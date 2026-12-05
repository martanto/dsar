"""Date, output-path, and waveform-completeness helpers for DSAR.

Example:
    >>> to_datetime("2025-01-01").year
    2025
"""

import os
import re
from typing import Literal, overload
from datetime import datetime

import numpy as np
from obspy import Trace, Stream


def ensure_dir(path: str) -> str:
    """Create a directory and its parents, leaving an empty path unchanged.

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
    """
    if path:
        os.makedirs(path, exist_ok=True)
    return path


def to_datetime(date: str | datetime, variable_name: str | None = None) -> datetime:
    """Parse an archive date or preserve an existing datetime.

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
    """
    if isinstance(date, datetime):
        return date

    variable_name = f"{variable_name}" if variable_name else "Date"

    try:
        return datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        raise ValueError(  # noqa: B904
            f"{variable_name} value {date} is not in valid YYYY-MM-DD format."
        )


@overload
def sort_dates(
    dates: list[str] | list[datetime],
    as_datetime: Literal[False] = False,
) -> list[str]: ...


@overload
def sort_dates(
    dates: list[str] | list[datetime],
    as_datetime: Literal[True],
) -> list[datetime]: ...


def sort_dates(
    dates: list[str] | list[datetime], as_datetime: bool = False
) -> list[str] | list[datetime]:
    """Sort dates chronologically and select string or datetime output.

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
    """
    sorted_datetimes: list[datetime] = sorted(to_datetime(_date) for _date in dates)

    if as_datetime:
        return sorted_datetimes

    return [_date.strftime("%Y-%m-%d") for _date in sorted_datetimes]


def normalize_dates(
    start_date: str | datetime,
    end_date: str | datetime,
) -> tuple[datetime, datetime, str, str]:
    """Set date endpoints to daily boundary times and format their dates.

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
    """
    _start_date = to_datetime(start_date).replace(hour=0, minute=0, second=0)
    _end_date = to_datetime(end_date).replace(hour=23, minute=59, second=59)

    start_date_str = _start_date.strftime("%Y-%m-%d")
    end_date_str = _end_date.strftime("%Y-%m-%d")

    return _start_date, _end_date, start_date_str, end_date_str


def validate_date_ranges(
    start_date: str | datetime, end_date: str | datetime
) -> tuple[datetime, datetime, int]:
    """Validate ordered date endpoints, allowing a single archive day.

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
    """
    if isinstance(start_date, str):
        start_date = to_datetime(start_date)
    if isinstance(end_date, str):
        end_date = to_datetime(end_date)

    start_date_str = start_date.strftime("%Y-%m-%d")
    end_date_str = end_date.strftime("%Y-%m-%d")

    if start_date > end_date:
        raise ValueError(
            f"Start date ({start_date_str}) must not be later than end date ({end_date_str})"
        )

    n_days: int = int((end_date - start_date).days)

    return start_date, end_date, n_days


def resolve_output_dir(
    output_dir: str | None,
    root_dir: str | None,
    default_subpath: str,
) -> str:
    """Resolve an output path against a root or the working directory.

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
    """
    anchor = root_dir if root_dir is not None else os.getcwd()
    if output_dir is None:
        return os.path.join(anchor, default_subpath)
    if os.path.isabs(output_dir):
        return output_dir
    return os.path.join(anchor, output_dir)


def slugify(text: str, hyphen: str = "-") -> str:
    """Convert text to a lowercase ASCII slug using a chosen separator.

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
    """
    s = text.lower()
    s = re.sub(r"[\s_]+", hyphen, s)
    escaped = re.escape(hyphen)
    s = re.sub(rf"[^a-z0-9{escaped}]", "", s)
    s = re.sub(rf"{escaped}+", hyphen, s)
    return s.strip(hyphen)


def get_completeness(stream_or_trace: Stream | Trace) -> float:
    """Measure finite, unmasked samples as a fraction of one full UTC day.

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
    """
    if isinstance(stream_or_trace, Stream):
        stream = stream_or_trace.copy()
        if not stream:
            return 0.0
        for item in stream:
            item.data = np.ma.masked_invalid(np.ma.asarray(item.data, dtype=float))
        stream.merge(method=0, fill_value=None)
        if len(stream) != 1:
            raise ValueError("Expected one channel with a consistent sampling rate.")
        trace = stream[0]
    elif isinstance(stream_or_trace, Trace):
        trace = stream_or_trace
    else:
        raise TypeError("Expected an ObsPy Stream or Trace.")

    sampling_rate = trace.stats.sampling_rate
    total_samples = sampling_rate * 60 * 60 * 24
    samples = np.ma.asarray(trace.data, dtype=float).filled(np.nan)
    n_samples = np.count_nonzero(np.isfinite(samples))
    return min(1.0, float(n_samples / total_samples))
