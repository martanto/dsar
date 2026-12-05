"""CLI argument validation, API forwarding, and output integration."""

from pathlib import Path
from datetime import date
from unittest.mock import patch

import pandas as pd
import pytest
from click.testing import CliRunner

from dsar.config import DsarConfig
from dsar.cli.main import main
from dsar.cli.commands.calculate import today, previous, calculate, relative_calculate


def arguments(archive: Path) -> list[str]:
    return [
        "calculate",
        "--nslc",
        "VG.OJN..EHZ",
        "--start-date",
        "2025-01-01",
        "--end-date",
        "2025-01-02",
        "--sds-dir",
        str(archive),
    ]


def test_help_and_version():
    runner = CliRunner()
    assert "calculate" in runner.invoke(main, ["--help"]).output
    assert runner.invoke(main, ["--version"]).exit_code == 0
    result = runner.invoke(main, ["calculate", "--help"])
    assert result.exit_code == 0
    assert "--minimum-completion-ratio" in result.output


def test_calculate_forwards_all_options(tmp_path):
    with patch("dsar.cli.commands.calculate.DSAR") as constructor:
        result = CliRunner().invoke(
            main,
            arguments(tmp_path)
            + [
                "--channel-type",
                "D",
                "--window",
                "30min",
                "--minimum-completion-ratio",
                "0.75",
                "--output-dir",
                "results",
                "--root-dir",
                str(tmp_path),
                "--overwrite",
                "--n-jobs",
                "-1",
                "--verbose",
            ],
        )
    assert result.exit_code == 0, result.output
    constructor.assert_called_once_with(
        network="VG",
        station="OJN",
        location="",
        channel="EHZ",
        start_date="2025-01-01",
        end_date="2025-01-02",
        sds_dir=str(tmp_path),
        channel_type="D",
        window="30min",
        minimum_completion_ratio=0.75,
        output_dir="results",
        root_dir=str(tmp_path),
        overwrite=True,
        n_jobs=-1,
        verbose=True,
    )
    constructor.return_value.run.assert_called_once_with()
    constructor.return_value.set_lower_freq_band.assert_not_called()
    constructor.return_value.set_higher_freq_band.assert_not_called()


@pytest.mark.parametrize("option", ["--lower-bands", "--higher-bands"])
@pytest.mark.parametrize(
    "value", ["2", "2,4,8", "a,4", "4,2", "2,2", "0,4", "-2,4", "nan,4", "2,inf"]
)
def test_invalid_frequency_bands(tmp_path, option, value):
    with patch("dsar.cli.commands.calculate.DSAR") as constructor:
        result = CliRunner().invoke(main, arguments(tmp_path) + [option, value])
    assert result.exit_code == 2, result.output
    assert option in result.output
    constructor.assert_not_called()


@pytest.mark.parametrize(
    ("options", "band_dir", "lower", "higher"),
    [
        (
            ["--lower-bands", "2,4", "--higher-bands", "4,16"],
            "2.0-4.0_4.0-16.0Hz_10min",
            (2, 4),
            (4, 16),
        ),
        (["--lower-bands", "2.5,4"], "2.5-4.0_8.0-16.0Hz_10min", (2.5, 4), (8, 16)),
        (["--higher-bands", "4,16"], "4.5-8.0_4.0-16.0Hz_10min", (4.5, 8), (4, 16)),
    ],
)
def test_custom_frequency_bands_saved_in_output_and_config(
    tmp_path, options, band_dir, lower, higher
):
    output = tmp_path / "output"
    result = CliRunner().invoke(
        main, arguments(tmp_path) + ["--output-dir", str(output)] + options
    )
    assert result.exit_code == 0, result.output
    directory = output / "VG.OJN..EHZ" / band_dir
    assert (directory / "VG.OJN..EHZ_2025-01-01_2025-01-02.csv").exists()
    config = DsarConfig.load(directory / "config.yaml")
    for band, expected in [
        (config.lower_freq_band, lower),
        (config.higher_freq_band, higher),
    ]:
        assert (band.bandpass_lower_freq, band.bandpass_higher_freq) == expected
        assert band.highpass_freq == 0.1
        assert band.corners == 4


@pytest.mark.parametrize(
    ("option", "value"),
    [
        ("--nslc", "VG.OJN.EHZ"),
        ("--nslc", "VG...EHZ"),
        ("--nslc", "VG.OJN./.EHZ"),
        ("--channel-type", "/"),
        ("--start-date", "2025-02-30"),
        ("--end-date", "2024-12-31"),
        ("--minimum-completion-ratio", "1.1"),
        ("--n-jobs", "0"),
        ("--window", "invalid"),
        ("--window", "0min"),
        ("--window", "-10min"),
        ("--window", "1ME"),
    ],
)
def test_invalid_arguments_do_not_process(tmp_path, option, value):
    with patch("dsar.cli.commands.calculate.DSAR") as constructor:
        result = CliRunner().invoke(main, arguments(tmp_path) + [option, value])
    assert result.exit_code == 2, result.output
    assert option in result.output
    constructor.assert_not_called()


def test_required_arguments_and_missing_archive(tmp_path):
    runner = CliRunner()
    assert runner.invoke(main, ["calculate"]).exit_code == 2
    result = runner.invoke(main, arguments(tmp_path / "missing"))
    assert result.exit_code == 2
    assert "--sds-dir" in result.output


def test_calculate_creates_outputs_and_reuses_daily_cache(tmp_path):
    output = tmp_path / "output"
    daily = output / "VG.OJN..EHZ" / "4.5-8.0_8.0-16.0Hz_10min" / "daily"
    daily.mkdir(parents=True)
    pd.DataFrame(
        {"values": [1.234]},
        index=pd.DatetimeIndex(["2025-01-01"], name="datetime"),
    ).to_csv(daily / "2025-01-01.csv")
    result = CliRunner().invoke(
        main,
        arguments(tmp_path)
        + [
            "--output-dir",
            str(output),
        ],
    )
    assert result.exit_code == 0, result.output
    combined = daily.parent / "VG.OJN..EHZ_2025-01-01_2025-01-02.csv"
    assert str(combined) in result.output
    assert pd.read_csv(combined)["values"].tolist() == [1.234]
    assert (daily.parent / "config.yaml").exists()


def test_processing_error_is_readable(tmp_path):
    with patch(
        "dsar.cli.commands.calculate.DSAR", side_effect=OSError("unreadable archive")
    ):
        result = CliRunner().invoke(main, arguments(tmp_path))
    assert result.exit_code == 1
    assert "Error: unreadable archive" in result.output


def relative_arguments(tmp_path):
    return ["--nslc", "VG.OJN..EHZ", "--sds-dir", str(tmp_path)]


@pytest.mark.parametrize(
    ("current", "days", "expected_start"),
    [
        (date(2026, 12, 4), 3, "2026-12-02"),
        (date(2026, 12, 4), 1, "2026-12-04"),
        (date(2026, 12, 1), 3, "2026-11-29"),
        (date(2026, 1, 1), 3, "2025-12-30"),
        (date(2024, 3, 1), 3, "2024-02-28"),
        (date(2024, 2, 29), 1, "2024-02-29"),
        (date(2025, 3, 1), 2, "2025-02-28"),
    ],
)
def test_previous_inclusive_calendar_dates(tmp_path, current, days, expected_start):
    with (
        patch("dsar.cli.commands.calculate.date") as clock,
        patch("dsar.cli.commands.calculate.DSAR") as constructor,
    ):
        clock.today.return_value = current
        result = CliRunner().invoke(
            relative_calculate,
            ["previous", "--days", str(days)] + relative_arguments(tmp_path),
        )
    assert result.exit_code == 0, result.output
    assert constructor.call_args.kwargs["start_date"] == expected_start
    assert constructor.call_args.kwargs["end_date"] == current.isoformat()
    clock.today.assert_called_once_with()
    constructor.return_value.run.assert_called_once_with()


def test_today_delegates_to_previous(tmp_path):
    with patch.object(previous, "callback") as callback:
        result = CliRunner().invoke(
            relative_calculate, ["today"] + relative_arguments(tmp_path)
        )
    assert result.exit_code == 0, result.output
    assert callback.call_args.kwargs["days"] == 1
    assert callback.call_args.kwargs["nslc"] == "VG.OJN..EHZ"


def test_today_and_previous_one_forward_identical_options(tmp_path):
    extra = [
        "--channel-type",
        "D",
        "--window",
        "30min",
        "--minimum-completion-ratio",
        "0.75",
        "--output-dir",
        "results",
        "--root-dir",
        str(tmp_path),
        "--overwrite",
        "--n-jobs",
        "-1",
        "--verbose",
        "--lower-bands",
        "2,4",
        "--higher-bands",
        "4,16",
    ]
    calls = []
    for command in (["today"], ["previous", "--days", "1"]):
        with (
            patch("dsar.cli.commands.calculate.date") as clock,
            patch("dsar.cli.commands.calculate.DSAR") as constructor,
        ):
            clock.today.return_value = date(2026, 12, 4)
            result = CliRunner().invoke(
                relative_calculate, command + relative_arguments(tmp_path) + extra
            )
        assert result.exit_code == 0, result.output
        calls.append(constructor.call_args.kwargs)
        constructor.return_value.run.assert_called_once_with()
        assert (
            constructor.return_value.set_lower_freq_band.call_args.kwargs[
                "bandpass_lower_freq"
            ]
            == 2
        )
        assert (
            constructor.return_value.set_higher_freq_band.call_args.kwargs[
                "bandpass_higher_freq"
            ]
            == 16
        )
    assert (
        calls[0]
        == calls[1]
        == {
            "network": "VG",
            "station": "OJN",
            "location": "",
            "channel": "EHZ",
            "start_date": "2026-12-04",
            "end_date": "2026-12-04",
            "sds_dir": str(tmp_path),
            "channel_type": "D",
            "window": "30min",
            "minimum_completion_ratio": 0.75,
            "output_dir": "results",
            "root_dir": str(tmp_path),
            "overwrite": True,
            "n_jobs": -1,
            "verbose": True,
        }
    )


@pytest.mark.parametrize(
    "value",
    [
        "0",
        "-1",
        "1.5",
        "nan",
        "inf",
        str(date(2026, 12, 4).toordinal() + 1),
        "9999999999999999999999",
    ],
)
def test_previous_rejects_invalid_days(tmp_path, value):
    with (
        patch("dsar.cli.commands.calculate.date") as clock,
        patch("dsar.cli.commands.calculate.DSAR") as constructor,
    ):
        clock.today.return_value = date(2026, 12, 4)
        result = CliRunner().invoke(
            relative_calculate,
            ["previous", "--days", value] + relative_arguments(tmp_path),
        )
    assert result.exit_code == 2, result.output
    assert "--days" in result.output
    constructor.assert_not_called()


@pytest.mark.parametrize("command", [today, previous])
def test_relative_commands_keep_options_except_dates(tmp_path, command):
    names = {param.name for param in command.params}
    original = {param.name for param in calculate.params} - {"start_date", "end_date"}
    assert names - {"days"} == original
    help_result = CliRunner().invoke(command, ["--help"])
    assert help_result.exit_code == 0
    assert "--start-date" not in help_result.output
    assert "--end-date" not in help_result.output
    for flag in ("--start-date", "--end-date"):
        args = relative_arguments(tmp_path) + [flag, "2026-12-04"]
        if command is previous:
            args += ["--days", "1"]
        result = CliRunner().invoke(command, args)
        assert result.exit_code == 2
        assert "No such option" in result.output


def test_previous_requires_days(tmp_path):
    result = CliRunner().invoke(
        relative_calculate, ["previous"] + relative_arguments(tmp_path)
    )
    assert result.exit_code == 2
    assert "--days" in result.output
