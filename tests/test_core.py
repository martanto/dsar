"""Unit tests for the refactored DSAR API using synthetic daily results.

Waveform I/O and displacement filtering are exercised in test_displacement.py.
"""

from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest
from obspy import Trace, Stream, UTCDateTime

from dsar import DSAR
from dsar.dataclass import JobResult, FrequencyBand


@pytest.fixture
def dsar_instance(tmp_path: Path) -> DSAR:
    return DSAR(
        sds_dir=str(tmp_path),
        start_date="2025-01-01",
        end_date="2025-01-03",
        station="OJN",
        channel="EHZ",
        network="VG",
        location="00",
        output_dir=str(tmp_path / "output"),
    )


@pytest.mark.parametrize(
    "frequencies",
    [
        (-0.1, 4.5, 8.0, 4),
        (0.1, -1.0, 8.0, 4),
        (0.1, 8.0, 4.5, 4),
        (0.1, 8.0, 8.0, 4),
        (0.1, 4.5, 8.0, 0),
    ],
)
def test_frequency_band_rejects_invalid_parameters(frequencies):
    with pytest.raises(ValueError):
        FrequencyBand(*frequencies)


def test_frequency_band_defaults(dsar_instance: DSAR):
    assert dsar_instance.lower_freq_band == FrequencyBand(0.1, 4.5, 8.0)
    assert dsar_instance.higher_freq_band == FrequencyBand(0.1, 8.0, 16.0)


def test_custom_frequency_bands(dsar_instance: DSAR):
    dsar_instance.set_lower_freq_band(0.01, 0.1, 0.5, corners=2)
    dsar_instance.set_higher_freq_band(0.5, 1.0, 4.0, corners=6)

    assert dsar_instance.lower_freq_band == FrequencyBand(0.01, 0.1, 0.5, 2)
    assert dsar_instance.higher_freq_band == FrequencyBand(0.5, 1.0, 4.0, 6)


def test_calculate_returns_band_ratio(dsar_instance: DSAR):
    dsar_instance.minimum_completion_ratio = 0
    index = pd.date_range("2025-01-01", periods=3, freq="10min", name="datetime")
    lower = pd.Series([6.0, 12.0, np.nan], index=index)
    higher = pd.Series([2.0, 3.0, np.nan], index=index)
    stream = Stream([Trace(data=np.ones(10))])

    with patch.object(dsar_instance, "_get_stream", return_value=stream):
        with patch.object(
            dsar_instance, "_calculate_displacement", return_value=[lower, higher]
        ):
            result = dsar_instance.calculate("2025-01-01")

    expected = pd.DataFrame({"values": [3.0, 4.0]}, index=index[:2])
    pd.testing.assert_frame_equal(result, expected)


def test_calculate_no_data(dsar_instance: DSAR, tmp_path: Path):
    output_file = tmp_path / "empty.csv"
    with patch.object(dsar_instance, "_get_stream", return_value=Stream()):
        result = dsar_instance.calculate("2025-01-01", str(output_file))

    assert result.empty
    assert not output_file.exists()


def test_calculate_skips_incomplete_day(dsar_instance: DSAR):
    trace = Trace(data=np.ones(100), header={"sampling_rate": 100.0})
    with patch.object(dsar_instance, "_get_stream", return_value=Stream([trace])):
        with patch.object(dsar_instance, "_calculate_displacement") as filtering:
            result = dsar_instance.calculate("2025-01-01")

    assert result.empty
    filtering.assert_not_called()


def test_run_processes_and_combines_all_dates(dsar_instance: DSAR):
    dates = pd.date_range("2025-01-01", "2025-01-03", name="datetime")
    frames = [
        pd.DataFrame({"values": [float(i + 1)]}, index=dates[i : i + 1])
        for i in range(3)
    ]
    with patch.object(
        dsar_instance,
        "_run_job",
        side_effect=[JobResult(dataframe=frame) for frame in frames],
    ) as worker:
        assert dsar_instance.run() is dsar_instance

    assert [call.args for call in worker.call_args_list] == list(enumerate(dates))
    pd.testing.assert_frame_equal(dsar_instance.df, pd.concat(frames))
    assert Path(dsar_instance.output_file).exists()


def test_run_sequential_when_n_jobs_one(dsar_instance: DSAR):
    with patch("dsar.dsar.Parallel") as parallel:
        with patch.object(dsar_instance, "_run_job", return_value=JobResult()):
            dsar_instance.run()

    parallel.assert_not_called()


@pytest.mark.parametrize(
    "requested, expected", [(1, 1), (4, 4), (8, 6), (-1, 6), (-4, 5)]
)
def test_worker_count_reserves_two_cpus(monkeypatch, requested, expected):
    monkeypatch.setattr("dsar.dsar.cpu_count", lambda: 8)
    assert DSAR._resolve_n_jobs(requested) == expected


def test_worker_count_rejects_zero():
    with pytest.raises(ValueError, match="nonzero"):
        DSAR._resolve_n_jobs(0)


def test_sds_filepath_handles_leap_day(dsar_instance: DSAR):
    expected = (
        Path(dsar_instance.sds_dir)
        / "2024"
        / "VG"
        / "OJN"
        / "EHZ.D"
        / "VG.OJN.00.EHZ.D.2024.060"
    )
    assert Path(dsar_instance._get_filepath(pd.Timestamp("2024-02-29"))) == expected


def test_to_series_preserves_input_and_ignores_missing_samples():
    trace = Trace(
        data=np.array([-2.0, 2.0, np.nan, np.inf]),
        header={"sampling_rate": 2.0, "starttime": UTCDateTime("2025-01-01")},
    )
    original = trace.data.copy()

    result = DSAR.to_series(trace)

    expected = pd.Series(
        [2.0, 2.0, np.nan, np.nan],
        index=pd.date_range(
            "2025-01-01", periods=4, freq="500ms", name="datetime"
        ).as_unit("ns"),
        name="values",
    )
    pd.testing.assert_series_equal(result, expected, check_freq=False)
    np.testing.assert_array_equal(trace.data, original)
