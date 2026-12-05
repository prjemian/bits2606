"""Offline tests for the ADSim one-dimensional fly-scan example."""

import asyncio
from pathlib import Path
from types import SimpleNamespace

import h5py
import numpy as np
import pytest
from flyscan import calculate_geometry
from flyscan import calibrate_timestamp_offset
from flyscan import configure_flyscan_detector
from flyscan import correlate_frames
from flyscan import create_master_file
from flyscan import estimate_clock_offset
from flyscan import read_detector_frame_timestamps


class FakeSignal:
    """testing"""

    def __init__(self):
        """testing"""
        self.values = []

    async def set(self, value):
        """testing"""
        self.values.append(value)


class FakeDataLogic:
    """testing"""

    datakey_suffix = "-hdf"

    async def prepare_unbounded(self, datakey_name):
        """testing"""
        self.datakey_name = datakey_name


def test_detector_setup_uses_nonblocking_plugins_and_waits_for_plugins():
    """testing"""
    driver = SimpleNamespace(image_mode=FakeSignal(), wait_for_plugins=FakeSignal())
    image = SimpleNamespace(blocking_callbacks=FakeSignal())
    detector = SimpleNamespace(
        name="adsimdet",
        driver=driver,
        image=image,
        _data_logics=[FakeDataLogic()],
    )
    asyncio.run(configure_flyscan_detector(detector))
    assert driver.image_mode.values == ["Continuous"]
    assert driver.wait_for_plugins.values == [True]
    assert image.blocking_callbacks.values == [False]
    assert detector._data_logics[0].datakey_name == "adsimdet-hdf"


def test_detector_setup_allows_older_plugin_interface():
    """testing"""
    detector = SimpleNamespace(
        name="adsimdet",
        driver=SimpleNamespace(image_mode=FakeSignal(), wait_for_plugins=FakeSignal()),
        _data_logics=[FakeDataLogic()],
    )
    asyncio.run(configure_flyscan_detector(detector))
    assert detector.driver.wait_for_plugins.values == [True]


def test_geometry_uses_endpoint_frame_count():
    """testing"""
    geometry = calculate_geometry(0, 5, spacing=1, period=0.1, taxi=0.5, overshoot=0.5)
    assert geometry.expected_frames == 6
    assert geometry.velocity == pytest.approx(10)
    assert geometry.taxi_start == pytest.approx(-0.5)
    assert geometry.overshoot_end == pytest.approx(5.5)


def test_geometry_rejects_reverse_scan():
    """testing"""
    with pytest.raises(ValueError, match="forward"):
        calculate_geometry(5, 0, spacing=1, period=0.1)


def test_estimate_clock_offset_aligns_timestamp_ranges():
    """testing"""
    assert estimate_clock_offset([100.0, 101.0], [1100.0, 1101.0]) == pytest.approx(
        1000.0
    )


def test_read_detector_frame_timestamps_prefers_hdf5_dataset(tmp_path: Path):
    """testing"""
    raw_path = tmp_path / "raw.h5"
    with h5py.File(raw_path, "w") as raw:
        raw.create_dataset("/entry/data/data", shape=(3, 2, 2), dtype="u1")
        raw.create_dataset("/entry/data/time", data=[10.0, 11.0, 12.0])
    result = read_detector_frame_timestamps(raw_path)
    np.testing.assert_array_equal(result["frame_index"], [0, 1, 2])
    np.testing.assert_allclose(result["timestamp"], [10.0, 11.0, 12.0])
    assert result["timestamp_dataset"] == "/entry/data/time"


def test_calibrate_timestamp_offset_reports_residuals():
    """testing"""
    result = calibrate_timestamp_offset([10.0, 11.0, 12.0], [10.25, 11.25, 12.25])
    assert result["offset"] == pytest.approx(0.25)
    assert result["rms_residual"] == pytest.approx(0.0)


def test_correlate_frames_excludes_preroll_and_tail():
    """testing"""
    result = correlate_frames(
        frame_timestamps=[0.0, 1.0, 2.0, 3.0, 4.0],
        motor_timestamps=np.arange(-1.0, 6.0),
        motor_positions=np.arange(-1.0, 6.0),
        start=1.0,
        end=3.0,
    )
    np.testing.assert_array_equal(result["frame_index"], [1, 2, 3])
    np.testing.assert_allclose(result["motor_position"], [1, 2, 3])


def test_correlate_frames_supports_all_exposure_phases():
    """testing"""
    kwargs = dict(
        frame_timestamps=[1.0],
        motor_timestamps=[0.0, 2.0],
        motor_positions=[0.0, 2.0],
        start=0.0,
        end=2.0,
        exposure_time=0.5,
        period=1.0,
        clock_offset=0.25,
        detector_phase_offset=-0.5,
    )
    for phase, expected in {
        "start_acquisition": 0.75,
        "mid_exposure": 1.0,
        "end_exposure": 1.25,
    }.items():
        result = correlate_frames(position_phase=phase, **kwargs)
        assert result["motor_position"] == pytest.approx([expected])
        assert result[f"position_{phase}"] == pytest.approx([expected])


def test_correlate_frames_selects_raw_positions_with_readback_jitter():
    """testing"""
    result = correlate_frames(
        frame_timestamps=[1.0, 2.0, 3.0],
        motor_timestamps=[0.0, 1.0, 2.0, 3.0, 4.0],
        motor_positions=[0.0, 1.0, 0.99, 2.0, 3.0],
        start=0.0,
        end=3.0,
    )
    np.testing.assert_array_equal(result["frame_index"], [0, 1, 2])
    np.testing.assert_allclose(result["motor_position"], [1.0, 0.99, 2.0])


def test_correlate_frames_sorts_detector_timestamps():
    """testing"""
    result = correlate_frames(
        frame_timestamps=[2.0, 1.0],
        motor_timestamps=[0.0, 1.0, 2.0, 3.0],
        motor_positions=[0.0, 1.0, 2.0, 3.0],
        start=0.0,
        end=3.0,
        frame_indices=[20, 10],
    )
    np.testing.assert_array_equal(result["frame_index"], [10, 20])
    np.testing.assert_allclose(result["motor_position"], [1.0, 2.0])


def test_correlate_frames_rejects_duplicate_motor_timestamps():
    """testing"""
    with pytest.raises(ValueError, match="duplicate"):
        correlate_frames([1.0], [0.0, 1.0, 1.0], [0.0, 1.0, 1.0], 0, 2)


def test_correlate_frames_applies_timestamp_offset():
    """testing"""
    result = correlate_frames(
        [1.0],
        [0.0, 1.0, 2.0],
        [0.0, 1.0, 2.0],
        0.0,
        2.0,
        clock_offset=-0.25,
    )
    np.testing.assert_allclose(result["motor_position"], [0.75])


def test_create_master_file_links_raw_and_creates_virtual_dataset(tmp_path: Path):
    """testing"""
    raw_path = tmp_path / "raw.h5"
    master_path = tmp_path / "master.h5"
    with h5py.File(raw_path, "w") as raw:
        raw.create_dataset("/entry/data/data", data=np.arange(20).reshape(5, 2, 2))
    geometry = calculate_geometry(0, 2, spacing=1, period=1)
    selected = {
        "frame_index": np.array([1, 3]),
        "timestamp": np.array([10.0, 12.0]),
        "motor_position": np.array([0.0, 2.0]),
    }
    create_master_file(master_path, raw_path, selected, geometry)
    with h5py.File(master_path, "r") as master:
        assert master["entry"].attrs["default"] == "flyscan_data"
        np.testing.assert_array_equal(
            master["entry/flyscan_data/data"][:], np.arange(20).reshape(5, 2, 2)[[1, 3]]
        )
        np.testing.assert_array_equal(
            master["entry/flyscan_data/frame_index"][:], [1, 3]
        )
        assert master["entry/images"].shape == (5, 2, 2)
        assert master["entry/flyscan_data"].attrs["raw_frame_count"] == 5
        assert master["entry/flyscan_data"].attrs["selected_frame_count"] == 2
