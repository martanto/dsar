"""Define axis, rolling median, marker, legend, and DSAR figure settings.

Example:
    >>> from dsar.dataclass.config_plot import RollingWindowHour
    >>> median = RollingWindowHour(hour="12h", color="black")
"""

from dataclasses import field, dataclass


@dataclass
class Marker:
    """Configure scatter marker appearance.

    Attributes:
        symbol (str): Matplotlib marker symbol; defaults to ``"o"``.
        size (int): Scatter marker area in points squared; defaults to ``2``.
        color (str): Matplotlib color; defaults to ``"black"``.
        alpha (float): Opacity from zero to one; defaults to ``0.1``.

    Example:
        >>> marker = Marker(color="red", alpha=0.5)
    """

    symbol: str = "o"
    size: int = 2
    color: str = "black"
    alpha: float = 0.1


@dataclass
class Legend:
    """Configure the figure legend.

    Attributes:
        n_cols (int): Number of legend columns; defaults to ``4``.
        fontsize (int): Text size in points; defaults to ``6``.
        frameon (bool): Whether to draw the frame; defaults to ``False``.

    Example:
        >>> legend = Legend(n_cols=2)
    """

    n_cols: int = 4
    fontsize: int = 6
    frameon: bool = False


@dataclass
class XAxis:
    """Configure the x-axis.

    Attributes:
        days_interval (int): Days between major date ticks; defaults to ``2``.
        label_fontsize (int): Date tick text size in points; defaults to ``6``.
        label_rotation (int): Date tick rotation in degrees; defaults to ``-15``.

    Example:
        >>> x_axis = XAxis(days_interval=1, label_rotation=0)
    """

    days_interval: int = 2
    label_fontsize: int = 6
    label_rotation: int = -15


@dataclass
class YAxis:
    """Configure the y-axis.

    Attributes:
        min (float): Lower amplitude limit; defaults to ``0``.
        max (float | None): Upper limit, or 1.05 times the maximum mean.
        label_fontsize (int): Axis title and tick text size in points;
            defaults to ``6``.

    Example:
        >>> y_axis = YAxis(min=0, max=100)
    """

    min: float = 0
    max: float | None = None
    label_fontsize: int = 6


@dataclass
class RollingWindowHour:
    """Configure the centered hourly median line.

    Attributes:
        hour (str): Pandas time-based rolling interval; defaults to ``"6h"``.
        color (str): Matplotlib line color; defaults to ``"tab:red"``.

    Example:
        >>> rolling_window = RollingWindowHour(hour="12h", color="blue")
    """

    hour: str = "6h"
    color: str = "tab:red"


@dataclass
class RollingWindowDay:
    """Configure the centered daily median line.

    Attributes:
        day (str): Pandas time-based rolling interval; defaults to ``"1d"``.
        color (str): Matplotlib line color; defaults to ``"tab:blue"``.

    Example:
        >>> rolling_window = RollingWindowDay(day="2d", color="green")
    """

    day: str = "1d"
    color: str = "tab:blue"


@dataclass
class RollingWindow:
    """Store independent settings for both centered rolling median lines.

    Attributes:
        median_hour (RollingWindowHour): Hourly interval and line color, created
            independently per instance with a ``"6h"`` default interval.
        median_day (RollingWindowDay): Daily interval and line color, created
            independently per instance with a ``"1d"`` default interval.

    Example:
        >>> rolling_window = RollingWindow(
        ...     median_hour=RollingWindowHour(hour="12h"),
        ...     median_day=RollingWindowDay(day="2d"),
        ... )
    """

    median_hour: RollingWindowHour = field(default_factory=RollingWindowHour)
    median_day: RollingWindowDay = field(default_factory=RollingWindowDay)


@dataclass
class ConfigPlot:
    """Store DSAR figure settings.
    
    Attributes:
        title (str | None): Figure title, or ``None`` for ``"DSAR"``.
        width (float): Figure width in inches; defaults to ``12``.
        height (float): Figure height in inches; defaults to ``3``.
        rolling_window (RollingWindow): Intervals and colors for the two centered
            median lines, defaulting to ``"6h"`` and ``"1d"``.
        x_axis (XAxis): Date tick settings, created independently per instance.
        y_axis (YAxis): Amplitude limits and text size, created independently
            per instance.
        marker (Marker): Scatter appearance, created independently per instance.
        legend (Legend): Legend appearance, created independently per instance.
    
    Example:
        >>> config = ConfigPlot(
        ...     title="Station OJN", width=10, y_axis=YAxis(max=100)
        ... )
    """

    title: str | None = None
    width: float = 12.0
    height: float = 3.0
    rolling_window: RollingWindow = field(default_factory=RollingWindow)
    x_axis: XAxis = field(default_factory=XAxis)
    y_axis: YAxis = field(default_factory=YAxis)
    marker: Marker = field(default_factory=Marker)
    legend: Legend = field(default_factory=Legend)
