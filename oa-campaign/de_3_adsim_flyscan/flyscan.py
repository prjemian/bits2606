"""One-dimensional ADSim fly-scan coordination and result construction."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from typing import Iterable

import h5py
import numpy as np
from bits2606.devices.area_detector_factories import ad_creator_async
from bluesky import plan_stubs as bps
from bluesky import preprocessors as bpp
from ophyd import EpicsMotor

logger = logging.getLogger(__name__)


def wait_for_async(coro):
    """Wait for one async signal operation from a Bluesky plan."""
    (task,) = yield from bps.wait_for([lambda: coro])
    return task.result()


@dataclass(frozen=True)
class FlyScanGeometry:
    """Derived forward-scan geometry in motor units and seconds."""

    start: float
    end: float
    spacing: float
    expected_frames: int
    period: float
    velocity: float
    taxi_start: float
    overshoot_end: float


def calculate_geometry(
    start: float,
    end: float,
    spacing: float,
    period: float,
    taxi: float = 0.0,
    overshoot: float = 0.0,
) -> FlyScanGeometry:
    """Calculate a forward fly-scan trajectory."""
    if end <= start:
        raise ValueError("end must be greater than start for a forward scan")
    if spacing <= 0:
        raise ValueError("spacing must be positive")
    if period <= 0:
        raise ValueError("period must be positive")
    if taxi < 0 or overshoot < 0:
        raise ValueError("taxi and overshoot must be non-negative")

    expected_frames = int(round((end - start) / spacing)) + 1
    if expected_frames < 2:
        raise ValueError("the scan must contain at least two useful frames")
    velocity = (end - start) / ((expected_frames - 1) * period)
    return FlyScanGeometry(
        start=start,
        end=end,
        spacing=spacing,
        expected_frames=expected_frames,
        period=period,
        velocity=velocity,
        taxi_start=start - taxi,
        overshoot_end=end + overshoot,
    )


def calibrate_timestamp_offset(
    source_timestamps: Iterable[float],
    reference_timestamps: Iterable[float],
    *,
    max_residual: float | None = None,
) -> dict[str, float]:
    """Estimate a constant offset from one timestamp scale to another.

    The returned offset is added to source timestamps. The two arrays must
    contain corresponding events in the same order.
    """
    source = np.asarray(tuple(source_timestamps), dtype=float)
    reference = np.asarray(tuple(reference_timestamps), dtype=float)
    if source.shape != reference.shape or source.size < 2:
        raise ValueError("at least two corresponding timestamps are required")
    if not np.isfinite(source).all() or not np.isfinite(reference).all():
        raise ValueError("timestamps must be finite")
    offsets = reference - source
    offset = float(np.median(offsets))
    residuals = offsets - offset
    rms = float(np.sqrt(np.mean(residuals**2)))
    if max_residual is not None and rms > max_residual:
        raise ValueError(
            f"timestamp calibration residual {rms:g} exceeds {max_residual:g}"
        )
    return {
        "offset": offset,
        "rms_residual": rms,
        "max_residual": float(np.max(np.abs(residuals))),
    }


def read_detector_frame_timestamps(
    raw_path: str | Path,
    *,
    timestamp_dataset: str | None = None,
    frame_dataset: str = "/entry/data/data",
) -> dict[str, np.ndarray | str]:
    """Read detector frame timestamps and indices from a raw HDF5 file."""
    preferred = (
        "/entry/data/time",
        "/entry/data/timestamp",
        "/entry/instrument/NDAttributes/NDArrayTimeStamp",
        "/entry/instrument/NDAttributes/NDArrayTimestamp",
    )
    with h5py.File(raw_path, "r") as hdf:
        frame_count = hdf[frame_dataset].shape[0]
        candidates = (timestamp_dataset,) if timestamp_dataset else preferred
        timestamp_path = next(
            (
                path
                for path in candidates
                if path
                and path in hdf
                and hdf[path].ndim == 1
                and hdf[path].shape[0] == frame_count
            ),
            None,
        )
        if timestamp_path is None:
            discovered: list[str] = []

            def collect(path: str, item: h5py.Dataset) -> None:
                name = path.lower()
                if (
                    item.ndim == 1
                    and item.shape[0] == frame_count
                    and any(token in name for token in ("time", "stamp"))
                ):
                    discovered.append(path)

            hdf.visititems(
                lambda path, item: collect(path, item)
                if isinstance(item, h5py.Dataset)
                else None
            )
            if len(discovered) != 1:
                raise KeyError(
                    "could not identify exactly one detector timestamp dataset; "
                    f"candidates={discovered!r}"
                )
            timestamp_path = discovered[0]
        timestamps = np.asarray(hdf[timestamp_path][()], dtype=float)
    if not np.isfinite(timestamps).all():
        raise ValueError(f"detector timestamps in {timestamp_path!r} are not finite")
    return {
        "frame_index": np.arange(frame_count, dtype=np.int64),
        "timestamp": timestamps,
        "timestamp_dataset": timestamp_path,
    }


def estimate_clock_offset(
    detector_timestamps: Iterable[float],
    motor_timestamps: Iterable[float],
) -> float:
    """Estimate a constant clock offset from acquisition-window midpoints."""
    detector_t = np.asarray(tuple(detector_timestamps), dtype=float)
    motor_t = np.asarray(tuple(motor_timestamps), dtype=float)
    if detector_t.size < 2 or motor_t.size < 2:
        raise ValueError("at least two timestamps are required per timebase")
    if not np.isfinite(detector_t).all() or not np.isfinite(motor_t).all():
        raise ValueError("timestamps must be finite")
    detector_span = detector_t.max() - detector_t.min()
    motor_span = motor_t.max() - motor_t.min()
    if detector_span <= 0 or motor_span <= 0:
        raise ValueError("timestamp ranges must have positive span")
    return float(
        (motor_t.min() + motor_t.max()) / 2 - (detector_t.min() + detector_t.max()) / 2
    )


def correlate_frames(
    frame_timestamps: Iterable[float],
    motor_timestamps: Iterable[float],
    motor_positions: Iterable[float],
    start: float,
    end: float,
    *,
    frame_indices: Iterable[int] | None = None,
    clock_offset: float = 0.0,
    detector_phase_offset: float = 0.0,
    exposure_time: float = 0.0,
    period: float | None = None,
    position_phase: str = "start_acquisition",
) -> dict[str, np.ndarray]:
    """Interpolate motor positions at frame exposure phases.

    ``clock_offset`` aligns detector timestamps to the motor IOC timestamp
    scale. ``detector_phase_offset`` maps the detector timestamp to exposure
    start. The selected ``position_phase`` controls filtering; all three phase
    positions are returned for provenance.
    """
    phase_names = {"start_acquisition", "end_exposure", "mid_exposure"}
    if position_phase not in phase_names:
        raise ValueError(f"position_phase must be one of {sorted(phase_names)!r}")
    if exposure_time < 0:
        raise ValueError("exposure_time must be non-negative")
    if period is None:
        period = exposure_time
    if period < exposure_time:
        raise ValueError("period must be greater than or equal to exposure_time")

    frame_t = np.asarray(tuple(frame_timestamps), dtype=float)
    motor_t = np.asarray(tuple(motor_timestamps), dtype=float)
    motor_p = np.asarray(tuple(motor_positions), dtype=float)
    if motor_t.shape != motor_p.shape:
        raise ValueError("motor timestamps and positions must have matching shapes")
    if motor_t.size < 2:
        raise ValueError("at least two motor readbacks are required")
    if frame_indices is None:
        frame_i = np.arange(frame_t.size, dtype=np.int64)
    else:
        frame_i = np.asarray(tuple(frame_indices), dtype=np.int64)
    if frame_i.shape != frame_t.shape:
        raise ValueError("frame timestamps and indices must have matching shapes")
    if not np.isfinite(frame_t).all() or not np.isfinite(motor_t).all():
        raise ValueError("timestamps must be finite")
    if not np.isfinite(motor_p).all():
        raise ValueError("motor positions must be finite")

    order = np.argsort(motor_t, kind="stable")
    sorted_t = motor_t[order]
    sorted_p = motor_p[order]
    if np.any(np.diff(sorted_t) == 0):
        raise ValueError("duplicate motor timestamps cannot be correlated")
    frame_order = np.argsort(frame_t, kind="stable")
    detector_t = frame_t[frame_order]
    frame_i = frame_i[frame_order]
    start_t = detector_t + clock_offset + detector_phase_offset
    end_t = start_t + exposure_time
    mid_t = start_t + exposure_time / 2
    phase_times = {
        "start_acquisition": start_t,
        "end_exposure": end_t,
        "mid_exposure": mid_t,
    }
    _selected_t = phase_times[position_phase]
    in_time = (start_t >= sorted_t[0]) & (end_t <= sorted_t[-1])
    if not np.any(in_time) and detector_t.size:
        raise ValueError(
            "no detector frames overlap the motor timestamp range; "
            f"clock_offset={clock_offset:g}, detector_range="
            f"[{detector_t.min():g}, {detector_t.max():g}], motor_range="
            f"[{sorted_t[0]:g}, {sorted_t[-1]:g}]"
        )
    positions = {name: np.full(detector_t.shape, np.nan) for name in phase_times}
    for name, phase_t in phase_times.items():
        positions[name][in_time] = np.interp(phase_t[in_time], sorted_t, sorted_p)
    selected_positions_raw = positions[position_phase]
    selected = in_time & (
        (selected_positions_raw >= start) & (selected_positions_raw <= end)
    )
    selected_positions = selected_positions_raw[selected]
    return {
        "frame_index": frame_i[selected].astype(np.int64),
        "timestamp": detector_t[selected].astype(float),
        "start_acquisition_timestamp": start_t[selected].astype(float),
        "end_exposure_timestamp": end_t[selected].astype(float),
        "mid_exposure_timestamp": mid_t[selected].astype(float),
        "position_start_acquisition": positions["start_acquisition"][selected].astype(
            float
        ),
        "position_end_exposure": positions["end_exposure"][selected].astype(float),
        "position_mid_exposure": positions["mid_exposure"][selected].astype(float),
        "motor_position": selected_positions.astype(float),
        "candidate_motor_position": selected_positions_raw[in_time].astype(float),
        "candidate_frame_index": frame_i[in_time].astype(np.int64),
        "in_time_count": np.asarray(int(in_time.sum()), dtype=np.int64),
        "position_phase": position_phase,
        "in_time": in_time,
    }


def create_master_file(
    master_path: str | Path,
    raw_path: str | Path,
    selected: dict[str, np.ndarray],
    geometry: FlyScanGeometry,
    *,
    raw_dataset: str = "/entry/data/data",
) -> Path:
    """Create a selected-result master file linked to raw detector data."""
    master_path = Path(master_path)
    raw_path = Path(raw_path)
    indices = np.asarray(selected["frame_index"], dtype=np.int64)
    positions = np.asarray(selected["motor_position"], dtype=float)
    timestamps = np.asarray(selected["timestamp"], dtype=float)
    start_positions = np.asarray(
        selected.get("position_start_acquisition", positions), dtype=float
    )
    end_positions = np.asarray(
        selected.get("position_end_exposure", positions), dtype=float
    )
    mid_positions = np.asarray(
        selected.get("position_mid_exposure", positions), dtype=float
    )
    with h5py.File(raw_path, "r") as raw:
        source = raw[raw_dataset]
        if indices.size and (indices.min() < 0 or indices.max() >= source.shape[0]):
            raise IndexError("selected frame index is outside the raw dataset")
        layout = h5py.VirtualLayout(
            shape=(indices.size, *source.shape[1:]), dtype=source.dtype
        )
        for output_index, raw_index in enumerate(indices):
            layout[output_index] = h5py.VirtualSource(
                str(raw_path), raw_dataset, shape=source.shape
            )[raw_index]

    master_path.parent.mkdir(parents=True, exist_ok=True)
    with h5py.File(master_path, "w", libver="latest") as master:
        entry = master.create_group("entry")
        entry.attrs["default"] = "flyscan_data"
        entry["images"] = h5py.ExternalLink(raw_path.name, raw_dataset)
        result = entry.create_group("flyscan_data")
        result.create_virtual_dataset("data", layout)
        result.create_dataset("frame_index", data=indices)
        result.create_dataset("timestamp", data=timestamps)
        result.create_dataset("motor_position", data=positions)
        result.create_dataset("position_start_acquisition", data=start_positions)
        result.create_dataset("position_end_exposure", data=end_positions)
        result.create_dataset("position_mid_exposure", data=mid_positions)
        result.attrs["position_phase"] = str(
            selected.get("position_phase", "start_acquisition")
        )
        result.attrs["detector_timestamp_source"] = str(
            selected.get("timestamp_dataset", "raw_detector_file")
        )
        result.attrs["source"] = "raw_detector_file"
        result.attrs["start"] = geometry.start
        result.attrs["end"] = geometry.end
        result.attrs["expected_frame_count"] = geometry.expected_frames
        result.attrs["raw_frame_count"] = source.shape[0]
        result.attrs["selected_frame_count"] = indices.size
    return master_path


async def configure_flyscan_detector(detector: Any, *, num_capture: int = 0) -> None:
    """Prepare the async ADSim detector for unbounded stream capture."""
    if num_capture != 0:
        raise ValueError("fly scans require num_capture=0")
    await detector.driver.image_mode.set("Continuous")
    await detector.driver.wait_for_plugins.set(True)
    if hasattr(detector, "image") and hasattr(detector.image, "blocking_callbacks"):
        await detector.image.blocking_callbacks.set(False)
    data_logic = next(
        (
            logic
            for logic in detector._data_logics
            if hasattr(logic, "prepare_unbounded")
        ),
        None,
    )
    if data_logic is None:
        raise RuntimeError("detector has no unbounded HDF5 data logic")
    await data_logic.prepare_unbounded(detector.name + data_logic.datakey_suffix)


@bpp.run_decorator()
def flyscan(
    detector: Any,
    motor: EpicsMotor,
    geometry: FlyScanGeometry,
    *,
    detector_setup: Any | None = None,
):
    """Coordinate an ADSim stream and synchronous ``ophyd.EpicsMotor``.

    The detector must be connected and configured before entering this plan.
    The optional setup callback is a synchronous Bluesky plan used by tests or
    deployments that need final preparation immediately before capture.
    """
    if not isinstance(motor, EpicsMotor):
        raise TypeError("motor must be an ophyd.EpicsMotor")
    data_logic = next(
        (
            logic
            for logic in detector._data_logics
            if hasattr(logic, "prepare_unbounded")
        ),
        None,
    )
    acquire_logic = getattr(detector, "_acquire_logic", None)
    if data_logic is None or acquire_logic is None:
        raise RuntimeError("detector lacks unbounded data and acquire logic")
    try:
        yield from bps.monitor(motor.user_readback, name=f"{motor.name}_monitor")
        yield from bps.mv(motor, geometry.taxi_start, wait=True)
        if detector_setup is not None:
            yield from detector_setup(detector)
        yield from wait_for_async(acquire_logic.start_acquiring())
        yield from bps.mv(motor, geometry.overshoot_end)
    finally:
        yield from wait_for_async(acquire_logic.ensure_stopped())
        yield from wait_for_async(data_logic.stop())
        yield from bps.unmonitor(motor.user_readback)
        yield from bps.stop(motor)


__all__ = [
    "FlyScanGeometry",
    "calculate_geometry",
    "calibrate_timestamp_offset",
    "estimate_clock_offset",
    "read_detector_frame_timestamps",
    "correlate_frames",
    "create_master_file",
    "configure_flyscan_detector",
    "flyscan",
    "ad_creator_async",
]
