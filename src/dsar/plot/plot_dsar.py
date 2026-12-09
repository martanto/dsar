import os
from typing import Self, Literal
from datetime import datetime

import pandas as pd
import seaborn as sns
import matplotlib.dates as mdates
import matplotlib.pyplot as plt

from dsar.utils import ensure_dir, to_datetime
from dsar.logger import logger
from dsar.dataclass.config_plot import (
    XAxis,
    YAxis,
    Legend,
    Marker,
    ConfigPlot,
    RollingWindow,
    RollingWindowDay,
    RollingWindowHour,
)


sns.set_theme(style="whitegrid")


class PlotDsar:
    def __init__(
        self,
        df: pd.DataFrame,
        start_date: str | None = None,
        end_date: str | None = None,
        overwrite: bool = True,
        verbose: bool = False,
    ):
        self.df = df
        self.start_date_str = start_date
        self.end_date_str = end_date
        self.overwrite = overwrite
        self.verbose = verbose

        self.start_date: datetime | None = None
        self.end_date: datetime | None = None
        self.config = ConfigPlot()
        self.eruption_dates: list[datetime] = []
        self.figure: plt.Figure | None = None

    @classmethod
    def from_csv(
        cls,
        csv_file: str | os.PathLike[str],
        start_date: str | None = None,
        end_date: str | None = None,
        overwrite: bool = True,
        verbose: bool = False,
    ) -> Self:
        """Load DSAR statistics from CSV and initialize a plotter.

        Args:
            csv_file (str | os.PathLike[str]): CSV with ``datetime`` and ``mean``
                columns; ``datetime`` is parsed as the index.
            start_date (str | None, optional): First date, as in the constructor.
            end_date (str | None, optional): Last date, as in the constructor.
            overwrite (bool, optional): Stored overwrite flag; defaults to ``True``.
            verbose (bool, optional): Enable detailed logging; defaults to ``False``.

        Returns:
            Self: Initialized plotter with the loaded statistics.

        Raises:
            FileNotFoundError: If the CSV file does not exist.
            ValueError: If the CSV has no ``datetime`` column or invalid dates.

        Example:
            >>> plotter = PlotDsar.from_csv("dsar.csv")
            >>> figure = plotter.plot().show()
        """
        df = pd.read_csv(csv_file)

        if "datetime" not in df.columns:
            raise ValueError(
                "'datetime' column must exist in CSV. "
                f"Your columns: {df.columns.to_list()}"
            )

        df["datetime"] = pd.to_datetime(df["datetime"])
        df = df.set_index("datetime")

        return cls(
            df,
            start_date=start_date,
            end_date=end_date,
            overwrite=overwrite,
            verbose=verbose,
        )

    def _validate(self):
        """Validate required data and date bounds, then slice and sort the rows."""
        if not isinstance(self.df.index, pd.DatetimeIndex):
            raise TypeError(
                f"DataFrame must contain datetime index. Your index dolumn: {self.df.index.name}"
            )

        columns = self.df.columns.to_list()
        if "mean" not in columns:
            raise ValueError(
                f"'mean' column must exist in dataframe. Your columns: {columns}"
            )

        if self.start_date_str:
            self.start_date = to_datetime(self.start_date_str).replace(
                hour=0, minute=0, second=0
            )
            df_start_date = self.df.index.min()
            if self.start_date < df_start_date:
                raise ValueError(
                    f"Start date {self.start_date_str} is before start date Dataframe {df_start_date}"
                )
            self.df = self.df.loc[self.start_date :]

        if self.end_date_str:
            self.end_date = to_datetime(self.end_date_str).replace(
                hour=23, minute=59, second=59
            )
            df_end_date = self.df.index.max()
            if self.end_date > df_end_date:
                raise ValueError(
                    f"End date {self.end_date_str} is greater than end date Dataframe {df_end_date}"
                )
            self.df = self.df.loc[: self.end_date]

        self.df = self.df.sort_index()

        return None

    def add_eruptions(self, dates: list[str]) -> Self:
        """Append eruption markers that fall within the selected data range.

        Out-of-range dates are skipped, with warnings when verbose logging is enabled.

        Args:
            dates (list[str]): Eruption dates as ``YYYY-MM-DD`` strings.

        Returns:
            Self: This plotter with additional eruption markers.

        Raises:
            ValueError: If a date cannot be parsed.

        Example:
            >>> plotter = PlotDsar.from_csv("dsar.csv").add_eruptions(["2025-01-01"])
        """

        def _to_datetime(_dates: list[str]) -> list[datetime]:
            """Parse eruption dates and keep those within the selected data range."""
            __dates: list[datetime] = []
            df_start_date = self.df.index.min()
            df_end_date = self.df.index.max()
            for _date in _dates:
                try:
                    __date = to_datetime(_date)
                    if df_start_date <= __date <= df_end_date:
                        __dates.append(__date)
                    elif self.verbose:
                        logger.warning(
                            f"Eruption date {_date} is not in Dataframe date range "
                            f"{df_start_date} to {df_end_date}"
                        )
                    else:
                        continue

                except Exception as e:
                    raise ValueError(f"{_date} is not a valid date") from e

            return __dates

        self.eruption_dates.extend(_to_datetime(dates))

        return self

    def set_config(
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
    ) -> Self:
        """Replace figure appearance settings and return this plotter.
        
        Args:
            title (str | None, optional): Title, or ``None`` for ``"DSAR"``.
            width (float, optional): Figure width in inches; defaults to ``12``.
            height (float, optional): Figure height in inches; defaults to ``3``.
            median_hour (str, optional): Centered hourly median interval accepted
                by pandas rolling windows; defaults to ``"6h"``.
            median_hour_color (str, optional): Hourly median line color;
                defaults to ``"tab:red"``.
            median_day (str, optional): Centered daily median interval accepted
                by pandas rolling windows; defaults to ``"1d"``.
            median_day_color (str, optional): Daily median line color;
                defaults to ``"tab:blue"``.
            x_days_interval (int, optional): Days between major ticks; defaults to ``2``.
            x_label_fontsize (int, optional): Date tick size in points; defaults to ``6``.
            x_label_rotation (int, optional): Date rotation in degrees; defaults to ``-15``.
            y_min (float, optional): Lower amplitude limit; defaults to ``0``.
            y_max (float | None, optional): Upper limit, or 1.05 times the maximum mean.
            y_label_fontsize (int, optional): Y-axis title and tick text size in
                points; defaults to ``6``.
            marker_symbol (str, optional): Scatter symbol; defaults to ``"o"``.
            marker_size (int, optional): Scatter area in points squared; defaults to ``2``.
            marker_color (str, optional): Scatter color; defaults to ``"black"``.
            marker_alpha (float, optional): Scatter opacity; defaults to ``0.1``.
            legend_n_cols (int, optional): Legend columns; defaults to ``4``.
            legend_fontsize (int, optional): Legend text size in points; defaults to ``6``.
            legend_frameon (bool, optional): Draw legend frame; defaults to ``False``.
        
        Returns:
            Self: This plotter with replacement configuration.
        
        Example:
            >>> plotter = PlotDsar(df).set_config(
            ...     title="OJN", y_max=100, median_hour="12h", median_day="2d"
            ... )
        """
        self.config = ConfigPlot(
            title=title,
            width=width,
            height=height,
            rolling_window=RollingWindow(
                median_hour=RollingWindowHour(
                    hour=median_hour,
                    color=median_hour_color,
                ),
                median_day=RollingWindowDay(
                    day=median_day,
                    color=median_day_color,
                ),
            ),
            x_axis=XAxis(
                days_interval=x_days_interval,
                label_fontsize=x_label_fontsize,
                label_rotation=x_label_rotation,
            ),
            y_axis=YAxis(
                min=y_min,
                max=y_max,
                label_fontsize=y_label_fontsize,
            ),
            marker=Marker(
                symbol=marker_symbol,
                size=marker_size,
                color=marker_color,
                alpha=marker_alpha,
            ),
            legend=Legend(
                n_cols=legend_n_cols,
                fontsize=legend_fontsize,
                frameon=legend_frameon,
            ),
        )

        return self

    def plot(self) -> Self:
        df = self.df
        title = "DSAR" if self.config.title is None else self.config.title
        y_max = (
            df["mean"].max() * 1.05
            if self.config.y_axis.max is None
            else self.config.y_axis.max
        )

        fig, ax = plt.subplots(
            nrows=1,
            ncols=1,
            figsize=(self.config.width, self.config.height),
            sharex=True,
            tight_layout=True,
        )

        ax.scatter(
            x=df.index,
            y=df["mean"],
            marker=self.config.marker.symbol,
            color=self.config.marker.color,
            s=self.config.marker.size,
            alpha=self.config.marker.alpha,
            label="10min",
        )

        ax.plot(
            df.index,
            df["mean"]
            .rolling(
                window=self.config.rolling_window.median_hour.hour,
                center=True,
            )
            .median(),
            alpha=0.8,
            color=self.config.rolling_window.median_hour.color,
            linestyle="-.",
            linewidth=2,
            label=f"Median {self.config.rolling_window.median_hour.hour}",
        )

        ax.plot(
            df.index,
            df["mean"]
            .rolling(window=self.config.rolling_window.median_day.day, center=True)
            .median(),
            color=self.config.rolling_window.median_day.color,
            linestyle="-.",
            linewidth=2,
            label=f"Median {self.config.rolling_window.median_day.day}",
        )

        if len(self.eruption_dates) > 0:
            label_used = False
            for eruption_date in self.eruption_dates:
                ax.axvline(
                    x=eruption_date,  # ty:ignore[invalid-argument-type]
                    color="red",
                    linewidth=1.0,
                    linestyle="--",
                    label=None if label_used else "Eruption",
                )
                label_used = True

                ax.text(
                    x=eruption_date,  # ty:ignore[invalid-argument-type]
                    y=0.02,
                    s=eruption_date.strftime("%Y-%m-%d"),
                    transform=ax.get_xaxis_transform(),
                    rotation=90,
                    va="bottom",
                    ha="right",
                    fontsize=8,
                    color="black",
                    zorder=100,
                )

        ax.xaxis.set_major_locator(
            mdates.DayLocator(interval=self.config.x_axis.days_interval)
        )
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m-%d"))

        tick_labels = ax.get_xticklabels(which="major")
        for label in tick_labels:
            label.set(
                rotation=self.config.x_axis.label_rotation,
                horizontalalignment="left",
                fontsize=self.config.x_axis.label_fontsize,
            )

        ax.set_xlim(df.index.min(), df.index.max())
        ax.set_ylim(self.config.y_axis.min, y_max)
        ax.set_ylabel("Count", fontsize=self.config.y_axis.label_fontsize)
        ax.tick_params(axis="y", labelsize=self.config.y_axis.label_fontsize)
        ax.grid(True, which="major", linestyle="--", linewidth=0.5, alpha=0.7)

        ax.set_title(title, fontsize=10)
        ax.legend(
            loc="upper left",
            fontsize=self.config.legend.fontsize,
            frameon=self.config.legend.frameon,
            ncol=self.config.legend.n_cols,
        )

        self.figure = fig

        plt.close()

        return self

    def save(
        self,
        output_dir: str | None = None,
        filename: str | None = None,
        dpi: int = 300,
        file_type: Literal["pdf", "png"] = "png",
    ) -> str:
        """Save the latest figure, replacing an existing destination file.
        
        Call ``plot()`` before saving.
        
        Args:
            output_dir (str | None, optional): Destination directory, created if
                needed; defaults to ``output/figures`` under the current directory.
            filename (str | None, optional): Filename without extension; defaults
                to ``DSAR_{first_date}_{last_date}`` using the selected data range.
            dpi (int, optional): Export resolution; defaults to ``300``.
            file_type (Literal["pdf", "png"], optional): Format; defaults to ``"png"``.
        
        Returns:
            str: Saved figure path.
        
        Example:
            >>> path = PlotDsar(df).plot().save(filename="station_DSAR")
        """
        if self.figure is None:
            raise ValueError("Please run plot() first.")

        df_start_date = self.df.index.min().strftime("%Y-%m-%d")
        df_end_date = self.df.index.max().strftime("%Y-%m-%d")

        if output_dir is None:
            output_dir = os.path.join(os.getcwd(), "output", "figures")

        if filename is None:
            filename = f"DSAR_{df_start_date}_{df_end_date}"

        ensure_dir(output_dir)
        filepath = os.path.join(output_dir, f"{filename}.{file_type}")

        self.figure.savefig(filepath, dpi=dpi)

        if self.verbose:
            logger.info(f"Saved figure to {filepath}")

        return filepath

    def show(self) -> plt.Figure:
        """Return the latest figure for display by the caller.
        
        Call ``plot()`` first; this method does not open a display window.
        
        Returns:
            plt.Figure: The stored Matplotlib figure.
        
        Example:
            >>> figure = PlotDsar(df).plot().show()
        """
        if self.figure is None:
            raise ValueError("Please run plot() first.")

        return self.figure
