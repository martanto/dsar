"""Regression coverage for displacement filtering and daily worker execution."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from obspy import Trace, Stream, UTCDateTime

from dsar import DSAR


def make_processor(tmp_path: Path, n_jobs: int = 1) -> DSAR:
    return DSAR(
        station="OJN",
        channel="EHZ",
        location="00",
        start_date="2025-01-01",
        end_date="2025-01-02",
        sds_dir=str(tmp_path),
        output_dir=str(tmp_path / "output"),
        minimum_completion_ratio=0,
        window="10s",
        n_jobs=n_jobs,
    )


def make_trace(date: str = "2025-01-01") -> Trace:
    return Trace(
        data=np.random.default_rng(0).standard_normal(6000),
        header={
            "network": "VG",
            "station": "OJN",
            "location": "00",
            "channel": "EHZ",
            "sampling_rate": 100.0,
            "starttime": UTCDateTime(date),
        },
    )


@pytest.mark.parametrize("with_gap", [False, True])
def test_displacement_filters_both_bands_and_preserves_input(tmp_path, with_gap):
    processor = make_processor(tmp_path)
    trace = make_trace()
    if with_gap:
        trace.data = np.ma.array(trace.data, mask=False)
        trace.data[2000:4000] = np.ma.masked
    original = trace.copy()

    bands = processor._calculate_displacement(Stream([trace]))

    assert len(bands) == 2
    assert all(len(band) == 6 for band in bands)
    for band in bands:
        observed = band.dropna()
        assert not observed.empty
        assert np.isfinite(observed).all()
        assert (observed > 0).all()
        if with_gap:
            assert band.iloc[2:4].isna().all()
    assert trace == original


@pytest.mark.parametrize("corners", [2, 4])
def test_displacement_matches_original_separate_filters(tmp_path, corners):
    processor = make_processor(tmp_path)
    processor.set_lower_freq_band(0.1, 4.5, 8.0, corners=corners)
    processor.set_higher_freq_band(0.1, 8.0, 16.0, corners=corners)
    trace = make_trace()
    times = np.arange(trace.stats.npts) / trace.stats.sampling_rate
    trace.data = np.sin(2 * np.pi * 6 * times)

    actual = processor._calculate_displacement(Stream([trace]))

    for band, (lower, upper) in zip(actual, [(4.5, 8.0), (8.0, 16.0)], strict=True):
        expected_trace = trace.copy()
        expected_trace.detrend("demean")
        expected_trace.filter("highpass", freq=0.1, corners=corners)
        expected_trace.integrate()
        expected_trace.filter("highpass", freq=lower, corners=corners)
        expected_trace.filter("lowpass", freq=upper, corners=corners)
        expected = (
            processor.to_series(expected_trace)
            .resample(processor.window)
            .median()
            .round(3)
        )

        pd.testing.assert_series_equal(band, expected)


@pytest.mark.parametrize("n_jobs", [1, 2])
def test_run_processes_synthetic_miniseed(tmp_path, monkeypatch, n_jobs):
    # Keep this test deterministic on machines with fewer than four CPUs.
    monkeypatch.setattr("dsar.dsar.cpu_count", lambda: 4)
    processor = make_processor(tmp_path, n_jobs=n_jobs)
    for date in processor.dates:
        path = Path(processor._get_filepath(date))
        path.parent.mkdir(parents=True, exist_ok=True)
        make_trace(date.strftime("%Y-%m-%d")).write(str(path), format="MSEED")

    assert processor.run() is processor

    assert processor.n_jobs == n_jobs
    assert len(processor.df) == 12
    assert np.isfinite(processor.df["values"]).all()
    assert (processor.df["values"] > 0).all()
    saved = pd.read_csv(processor.output_file, index_col="datetime", parse_dates=True)
    saved.index = saved.index.as_unit("ns")
    pd.testing.assert_frame_equal(saved, processor.df)
    assert (Path(processor.filtered_dir) / "config.yaml").exists()
    assert len(processor.files) == 2
    for daily_file in processor.files:
        assert Path(daily_file).exists()


def test_run_reuses_daily_csv_without_reading_source(tmp_path, monkeypatch):
    processor = make_processor(tmp_path)
    for date in processor.dates:
        path = Path(processor._get_filepath(date))
        path.parent.mkdir(parents=True, exist_ok=True)
        make_trace(date.strftime("%Y-%m-%d")).write(str(path), format="MSEED")
    processor.run()
    expected = processor.df.round(3)

    def unexpected_calculation(*args, **kwargs):
        pytest.fail("A cached daily result should not be recalculated")

    monkeypatch.setattr(processor, "calculate", unexpected_calculation)
    processor.run()

    pd.testing.assert_frame_equal(processor.df, expected)
    assert len(processor.files) == 2
    assert list(processor.df.columns) == ["values"]


def test_output_paths_distinguish_windows(tmp_path):
    processor = make_processor(tmp_path)
    processor.run()
    first_output = Path(processor.output_file)
    first_daily_dir = processor.daily_dir
    first_contents = first_output.read_bytes()

    processor.window = "1min"
    processor.run()

    assert processor.output_file != str(first_output)
    assert processor.daily_dir != first_daily_dir
    assert first_output.read_bytes() == first_contents
    assert list(processor.df.columns) == ["values"]


@pytest.mark.parametrize("empty", [False, True])
def test_calculate_saves_only_nonempty_results(tmp_path, monkeypatch, empty):
    processor = make_processor(tmp_path)
    monkeypatch.setattr(processor, "_get_stream", lambda date: Stream([make_trace()]))
    if empty:
        missing = pd.Series(np.nan, index=pd.date_range("2025-01-01", periods=2))
        monkeypatch.setattr(
            processor, "_calculate_displacement", lambda stream: [missing, missing]
        )
    output_file = tmp_path / "daily.csv"

    result = processor.calculate("2025-01-01", str(output_file))

    assert result.empty == empty
    assert output_file.exists() != empty
    if not empty:
        saved = pd.read_csv(output_file, index_col="datetime", parse_dates=True)
        saved.index = saved.index.as_unit("ns")
        pd.testing.assert_frame_equal(saved, result.round(3), check_freq=False)


@pytest.mark.parametrize("extension", ["yaml", "yml", "json"])
@pytest.mark.parametrize("config_input", ["object", "string", "path"])
def test_config_round_trip_restores_custom_bands(tmp_path, extension, config_input):
    from dsar.config import DsarConfig

    processor = make_processor(tmp_path)
    processor.set_lower_freq_band(0.2, 3.0, 7.0, corners=2)
    processor.set_higher_freq_band(0.3, 9.0, 18.0, corners=6)
    config = processor.config
    path = tmp_path / f"config.{extension}"
    config.save(str(path))

    loaded = DsarConfig.load(str(path))
    source = {"object": loaded, "string": str(path), "path": path}[config_input]
    restored = DSAR.from_config(source)

    assert loaded.lower_freq_band == processor.lower_freq_band
    assert loaded.higher_freq_band == processor.higher_freq_band
    assert restored.lower_freq_band == processor.lower_freq_band
    assert restored.higher_freq_band == processor.higher_freq_band
    assert restored.window == processor.window
    assert "metrics" not in loaded.to_init_kwargs()
    assert "lower_freq_band" not in loaded.to_init_kwargs()
    assert "higher_freq_band" not in loaded.to_init_kwargs()
    restored.lower_freq_band.corners = 8
    assert loaded.lower_freq_band.corners == 2
    assert processor.lower_freq_band.corners == 2


def test_from_config_loads_run_snapshot(tmp_path):
    processor = make_processor(tmp_path)
    processor.set_lower_freq_band(0.2, 3.0, 7.0, corners=2)
    processor.set_higher_freq_band(0.3, 9.0, 18.0, corners=6)
    processor.run()

    restored = DSAR.from_config(Path(processor.filtered_dir) / "config.yaml")

    assert restored.config.to_init_kwargs() == processor.config.to_init_kwargs()
    assert restored.lower_freq_band == processor.lower_freq_band
    assert restored.higher_freq_band == processor.higher_freq_band


def test_config_defaults_load_without_band_definitions(tmp_path):
    from dsar.config import DsarConfig

    processor = make_processor(tmp_path)
    kwargs = processor.config.to_init_kwargs()
    config = DsarConfig.from_dict({**kwargs, "metrics": ["mean"]})
    restored = DSAR.from_config(config)

    assert restored.lower_freq_band == processor.lower_freq_band
    assert restored.higher_freq_band == processor.higher_freq_band
    assert not hasattr(restored, "metrics")
