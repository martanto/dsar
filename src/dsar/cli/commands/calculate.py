"""Calculate DSAR from a daily SDS waveform archive.

Example:
    >>> import dsar.cli.commands.calculate
"""

import re
import math
from typing import TypeVar
from datetime import date, datetime, timedelta
from collections.abc import Callable

import click
from pandas.tseries.frequencies import to_offset

from dsar import DSAR


_Command = TypeVar("_Command", bound=Callable[..., object])


def _parse_band(
    ctx: click.Context, param: click.Parameter, value: str | None
) -> tuple[float, float] | None:
    """Parse finite, increasing frequency cutoffs in Hz."""
    if value is None:
        return None
    try:
        lower, upper = (float(part) for part in value.split(","))
        if not (math.isfinite(lower) and math.isfinite(upper) and 0 < lower < upper):
            raise ValueError
    except ValueError:
        raise click.BadParameter(
            "expected two finite, positive cutoffs with LOW < HIGH, e.g. 2,4",
            ctx=ctx,
            param=param,
        )
    return lower, upper


def _processing_options(command: _Command) -> _Command:
    """Apply the shared processing options to a calculation command."""
    options = (
        click.option(
            "--nslc",
            required=True,
            metavar="NETWORK.STATION.LOCATION.CHANNEL",
            help="Waveform identifier; use two dots for an empty location (VG.OJN..EHZ).",
        ),
        click.option(
            "--sds-dir",
            required=True,
            type=click.Path(exists=True, file_okay=False, readable=True),
            help="SDS archive root containing the year directories.",
        ),
        click.option(
            "--channel-type", default="D", show_default=True, help="SDS data type."
        ),
        click.option(
            "--lower-bands",
            callback=_parse_band,
            metavar="LOW,HIGH",
            help="Numerator cutoffs in Hz after integration (default: 4.5,8.0).",
        ),
        click.option(
            "--higher-bands",
            callback=_parse_band,
            metavar="LOW,HIGH",
            help="Denominator cutoffs in Hz after integration (default: 8.0,16.0).",
        ),
        click.option(
            "--window", default="10min", show_default=True, help="Resampling interval."
        ),
        click.option(
            "--minimum-completion-ratio",
            type=click.FloatRange(0, 1),
            default=0.5,
            show_default=True,
            help="Minimum observed fraction of a full day.",
        ),
        click.option(
            "--output-dir",
            type=click.Path(file_okay=False),
            help="Output root; defaults to output beneath root-dir or the working directory.",
        ),
        click.option(
            "--root-dir",
            type=click.Path(file_okay=False),
            help="Base directory for relative output paths; defaults to the working directory.",
        ),
        click.option(
            "--overwrite", is_flag=True, help="Recalculate existing daily CSV files."
        ),
        click.option(
            "--n-jobs",
            type=int,
            default=1,
            show_default=True,
            help="Nonzero worker request; -1 requests all CPUs, capped to reserve two CPUs.",
        ),
        click.option(
            "--verbose", is_flag=True, help="Log additional processing details."
        ),
    )
    for option in reversed(options):
        command = option(command)
    return command


@click.command()
@_processing_options
@click.option(
    "--start-date",
    required=True,
    type=click.DateTime(formats=["%Y-%m-%d"]),
    help="First archive day (inclusive), YYYY-MM-DD.",
)
@click.option(
    "--end-date",
    required=True,
    type=click.DateTime(formats=["%Y-%m-%d"]),
    help="Last archive day (inclusive), YYYY-MM-DD.",
)
def calculate(
    nslc: str,
    start_date: datetime,
    end_date: datetime,
    sds_dir: str,
    channel_type: str,
    lower_bands: tuple[float, float] | None,
    higher_bands: tuple[float, float] | None,
    window: str,
    minimum_completion_ratio: float,
    output_dir: str | None,
    root_dir: str | None,
    overwrite: bool,
    n_jobs: int,
    verbose: bool,
) -> None:
    """Calculate and save daily and combined DSAR for an inclusive date range.
    
    Example:
        >>> from click.testing import CliRunner
        >>> result = CliRunner().invoke(calculate, ["--help"])
        >>> result.exit_code
        0
    """
    if not re.fullmatch(
        r"[A-Za-z0-9]+\.[A-Za-z0-9]+\.[A-Za-z0-9]*\.[A-Za-z0-9]+", nslc
    ):
        raise click.BadParameter(
            "expected NETWORK.STATION.LOCATION.CHANNEL with alphanumeric codes; "
            "location may be empty (VG.OJN..EHZ)",
            param_hint="--nslc",
        )
    if not re.fullmatch(r"[A-Za-z0-9]", channel_type):
        raise click.BadParameter(
            "expected a single alphanumeric SDS type", param_hint="--channel-type"
        )
    if end_date < start_date:
        raise click.BadParameter(
            "must be on or after --start-date", param_hint="--end-date"
        )
    if n_jobs == 0:
        raise click.BadParameter("must be nonzero", param_hint="--n-jobs")
    try:
        offset = to_offset(window.lower())
        if offset is None or offset.nanos <= 0:
            raise ValueError("interval must be positive")
    except ValueError:
        raise click.BadParameter(
            "expected a positive fixed interval such as 10min or 1h",
            param_hint="--window",
        )

    network, station, location, channel = nslc.split(".")
    try:
        processor = DSAR(
            network=network,
            station=station,
            location=location,
            channel=channel,
            start_date=start_date.strftime("%Y-%m-%d"),
            end_date=end_date.strftime("%Y-%m-%d"),
            sds_dir=sds_dir,
            channel_type=channel_type,
            window=window,
            minimum_completion_ratio=minimum_completion_ratio,
            output_dir=output_dir,
            root_dir=root_dir,
            overwrite=overwrite,
            n_jobs=n_jobs,
            verbose=verbose,
        )
        if lower_bands is not None:
            processor.set_lower_freq_band(
                highpass_freq=processor.lower_freq_band.highpass_freq,
                bandpass_lower_freq=lower_bands[0],
                bandpass_higher_freq=lower_bands[1],
                corners=processor.lower_freq_band.corners,
            )
        if higher_bands is not None:
            processor.set_higher_freq_band(
                highpass_freq=processor.higher_freq_band.highpass_freq,
                bandpass_lower_freq=higher_bands[0],
                bandpass_higher_freq=higher_bands[1],
                corners=processor.higher_freq_band.corners,
            )
        processor.run()
    except (ValueError, OSError) as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(f"Combined CSV: {processor.output_file}")


@click.group(name="calculate")
def relative_calculate() -> None:
    """Calculate DSAR for today or recent days using the local calendar date.
    
    Example:
        >>> from click.testing import CliRunner
        >>> result = CliRunner().invoke(relative_calculate, ["--help"])
        >>> result.exit_code
        0
    """


@relative_calculate.command()
@_processing_options
@click.option(
    "--days",
    required=True,
    type=click.IntRange(min=1),
    help="Number of calendar days including today; must fit in the calendar date range.",
)
@click.pass_context
def previous(ctx: click.Context, days: int, **options: object) -> None:
    """Calculate the last DAYS calendar days, including today.
    
    Example:
        >>> from click.testing import CliRunner
        >>> result = CliRunner().invoke(previous, ["--help"])
        >>> result.exit_code
        0
    """
    end = date.today()
    if days > end.toordinal():
        raise click.BadParameter(
            f"must be between 1 and {end.toordinal()} for today's date",
            param_hint="--days",
        )
    start = end - timedelta(days=days - 1)
    ctx.invoke(
        calculate,
        start_date=datetime.combine(start, datetime.min.time()),
        end_date=datetime.combine(end, datetime.min.time()),
        **options,
    )


@relative_calculate.command()
@_processing_options
@click.pass_context
def today(ctx: click.Context, **options: object) -> None:
    """Calculate today (equivalent to previous --days 1).
    
    Example:
        >>> from click.testing import CliRunner
        >>> result = CliRunner().invoke(today, ["--help"])
        >>> result.exit_code
        0
    """
    ctx.invoke(previous, days=1, **options)
