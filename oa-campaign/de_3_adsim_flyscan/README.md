# ADSim One-Dimensional Fly Scan

This example coordinates the asynchronous ADSim area detector with a synchronous
`ophyd.EpicsMotor` at `gp:m1`. It is a forward-only, software-correlated fly
scan intended for the ADSim IOC and motor IOC path used by APS development.

## Data Model

The detector runs continuously while the motor crosses the requested interval.
The raw detector HDF5 file is intentionally a superset of the useful data:
pre-roll frames and post-stop frames are expected because acquisition begins
before motor motion and queued detector frames finish after the motor stops.

The plan monitors the motor readback throughout the taxi, scan, and overshoot
trajectory. It then correlates detector frame timestamps with those motor
readback timestamps, interpolates motor positions, and selects frames satisfying
`start <= motor_position <= end`.

A selected master HDF5 file is then created. It contains:

- `/entry/images`, an external link to the raw detector dataset;
- `/entry/flyscan_data/data`, an HDF5 virtual dataset selecting useful frames;
- `/entry/flyscan_data/frame_index`, mapping selected frames to the raw stack;
- `/entry/flyscan_data/timestamp` and `motor_position` arrays; and
- count and scan-range metadata.

The selected master file is the primary user-facing result. The raw file remains
available for diagnostics and provenance.

## Configuration

The expected live setup is:

- ADSimDetector IOC prefix: `ad:`;
- synchronous motor PV prefix: `gp:m1`;
- IOC-visible detector root: `/tmp`;
- client-visible detector root: `/local/ioc/iocad/tmp`.

The notebook uses `SimpleTiledServer` with the client-visible root as readable
storage, matching the other campaign examples. Replace that server setup with a
production Tiled catalog without changing the acquisition or HDF5 result logic.

The detector is configured for continuous camera operation, HDF5 stream mode,
LZ4 compression, and `num_capture=0`. It follows Mark Rivers' recommended
Area Detector coordination: the camera uses `WaitForPlugins=Yes`, while the
image and HDF5 plugins use `BlockingCallbacks=No`. This lets plugins process in
their own threads while the camera waits for plugin completion before reporting
acquisition completion. The settings are applied only when the IOC exposes the
corresponding PVs; older IOC/test interfaces without `BlockingCallbacks` are
left unchanged and should not be treated as equivalent verification.

Capture is armed before detector acquisition, and detector acquisition starts
before motor motion.

## Timing Correlation

Motor readback timestamps are authoritative. Detector frame timestamps are read from the raw HDF5 file, not from a
Python-side detector monitor. The motor readback samples are read from their separate Bluesky monitor stream,
named `<motor>_monitor` (for this example, `m1_monitor`).
 The interpolation helper separates two
offsets: `clock_offset` aligns the detector-file and motor IOC timestamp scales,
while `detector_phase_offset` maps the detector timestamp to exposure start.
The user selects one of
`start_acquisition`, `end_exposure`, or `mid_exposure`; the default is
`start_acquisition`. All three interpolated positions are retained in the
result. The timestamp calibration helper estimates a constant clock offset and
reports residuals. `estimate_clock_offset()` provides a simple acquisition-window
estimate for this demonstration; a production workflow should replace it with a
validated calibration against the deployed IOC clocks. The selected HDF5 timestamp
dataset is recorded in the master-file metadata. These values should be calibrated
before treating positions as metrology data.

## Run

Open `de_3_adsim_flyscan.ipynb` after starting the ADSim and motor IOCs. The
notebook constructs the async detector and synchronous `EpicsMotor`, calculates
geometry, performs the fly scan, creates the linked master file, and retrieves
the selected result through Tiled.

Offline behavior is covered by `test_flyscan.py`; no IOC is needed for those
tests. Live completion against `ad:` plus `gp:m1` remains required before this
example is considered hardware verified.
