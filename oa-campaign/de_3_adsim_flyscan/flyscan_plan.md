# Fly-Scan Work Context

## Goal

Create one complete, user-facing one-dimensional fly-scan demonstration using the
ADSimDetector driver and an EPICS motor. The primary motor use case is the
synchronous `ophyd.EpicsMotor` with PV `gp:m1`, because that is the simplest path
for existing APS users. A simulated motor may support offline tests, but it is
not the primary demonstration.

The demonstration must explain that the raw detector file is a superset of the
useful scan data. The final result selects only frames whose exposure positions
fall inside the requested motor interval.

## Checklist

1. [x] Configure continuous ADSim acquisition with HDF5 stream mode, LZ4 compression,
       `num_capture=0`, `WaitForPlugins=Yes`, and non-blocking plugin callbacks.
2. [x] Move synchronous `ophyd.EpicsMotor("gp:m1")` to the taxi position and monitor
       its readback in a separate timestamped stream.
3. [x] Start detector acquisition before motor motion and complete the taxi, scan, and
       overshoot trajectory.
4. [x] Stop acquisition, drain queued detector data, flush the HDF5 file, and preserve
       the raw detector frame superset.
5. [x] Read detector frame timestamps from the raw HDF5 file rather than Python-side
       detector monitor timestamps.
6. [ ] Correlate HDF5 detector timestamps with motor readback timestamps, including a
       validated timestamp-scale calibration offset.
7. [x] Calculate start-of-acquisition, mid-exposure, and end-of-exposure motor
       positions; use `start_acquisition` as the default selection phase.
8. [x] Select in-range frames, retain raw frame indices and all phase positions, and
       construct the selected virtual dataset.
9. [ ] Write the selected master file to the agreed result directory and use the
       agreed NeXus group name and layout.
10. [ ] Integrate the selected result and run metadata with the apstools `NXWriter`.
11. [ ] Publish the raw and selected results through Tiled and report requested,
       expected, raw, selected, and final-shape values.
12. [ ] Run offline tests and complete reproducible ADSim plus `gp:m1` live
       verification before marking the fly-scan checklist complete.

## Decisions

- Use synchronous `ophyd.EpicsMotor` for the primary `gp:m1` path.
- Use motor readback timestamps as the authoritative source for frame-position
  correlation.
- Use timestamp-based interpolation as the normal method; formula-based
  interpolation is only a documented fallback.
- Preserve the raw HDF5 image stack.
- Expose selected frame indices and selected motor positions.
- Create a selected virtual dataset where practical, avoiding image-byte copies.
- Make the selected dataset the primary user-facing result while retaining the
  raw superset for diagnostics.
- Implement one-dimensional scanning first. Defer multi-axis trajectories.
- Use `num_capture=0` for normal fly acquisition.
- Start detector acquisition before motor motion.
- Treat detector stop, queue drain, and HDF5 flush as separate lifecycle steps.
- Do not claim hardware verification until the ADSim plus `gp:m1` IOC path has
  completed successfully.

## Source Material

Compare and consolidate:

- 6-ID-B non-async plan:
  `/home/beams/JEMIAN/Documents/projects/beam_lines/6idb-bits/src/polar_common/plans/flyscan_demo.py`
- 3-ID-C current implementation:
  `/home/beams1/JEMIAN/Documents/projects/beam_lines/3idc-bits/src/id3c/plans/flyscan_3idc.py`
- 3-ID-C frame-count explanation:
  `/home/beams1/JEMIAN/Documents/projects/beam_lines/3idc-bits/docs/source/explanation/flyscan_frame_count.md`
- 3-ID-C sandbox material:
  `/home/beams1/JEMIAN/Documents/sandbox/python/flyscan_3idc`

The sandbox may be stale. Compare it with the current 3-ID-C source before
reusing behavior.

## User-Facing Model

Explain the data flow plainly:

```text
raw detector frames
    frame 0   timestamp t0   motor position p0
    frame 1   timestamp t1   motor position p1
    ...
    frame N   timestamp tN   motor position pN

select frames where start <= motor_position <= end

final dataset = raw_images[selected_frame_indices, :, :]
```

The notebook/application note should show:

- requested motor range;
- requested frame spacing or exposure rate;
- expected useful frame count;
- raw captured frame count;
- selected useful frame count;
- selected frame indices;
- selected motor positions;
- final data shape.

Explain pre-roll and post-stop frames as expected raw frames that are excluded
by position-based selection, not as data-loss errors.

## Acquisition Lifecycle

1. Calculate useful frame count from motor range and requested frame spacing.
2. Calculate scan velocity, taxi/start position, and overshoot/end position.
3. Configure the ADSim camera for continuous acquisition.
4. Configure the HDF5 plugin for stream mode and unbounded capture.
5. Configure IOC/client paths and LZ4 compression.
6. Move `gp:m1` to the taxi start.
7. Arm the HDF5 stream and wait for readiness.
8. Start detector acquisition.
9. Start the motor fly motion.
10. Stop the motor at the final overshoot position.
11. Stop detector acquisition.
12. Drain queued detector frames.
13. Flush and close the HDF5 file.
14. Correlate detector timestamps with motor readback timestamps.
15. Select in-range frames and build the final selected dataset.
16. Publish/read the raw and selected results through `tiled.client`.

The cleanup path must stop the detector and motor if acquisition fails.

## Implementation Shape

Prefer one local fly-scan helper or plan that owns the lifecycle. It should use
the existing ADSim factory and HDF5 stream writer rather than creating another
detector abstraction.

Expected responsibilities:

- fly geometry and expected frame count;
- detector/motor start coordination;
- unbounded HDF5 stream preparation;
- detector stop, queue drain, and flush completion;
- frame timestamp extraction;
- motor readback timestamp interpolation;
- selected frame index and position generation;
- raw and selected dataset metadata;
- clear failure reporting for dropped, duplicate, non-monotonic, or insufficient
  frame/position data.

## Testing

Offline focused tests should cover:

- Fly geometry and frame-count calculations.
- Taxi and overshoot regions.
- Continuous camera configuration.
- `num_capture=0` configuration.
- HDF5 capture arming before acquisition.
- Detector/motor cleanup behavior.
- Queue drain and flush completion coordination.
- Timestamp-to-position interpolation.
- Pre-roll and post-stop frame exclusion.
- Selected frame indices and selected positions.
- HDF5 virtual dataset construction.
- Dropped, duplicated, non-monotonic, and insufficient timestamps.
- Plan-level behavior with mocked detector and synchronous `ophyd.EpicsMotor`.

Live verification should use ADSim plus `gp:m1` when available and confirm:

- fly acquisition completes;
- raw HDF5 data is readable;
- selected frame count matches the requested motor interval;
- selected positions are monotonic and within range;
- Tiled can retrieve the final selected result.

## Checklist Handling

The fly-scan checklist item remains incomplete until the asynchronous lifecycle
and at least one reproducible acquisition path are verified. Do not mark it
complete based only on unit tests or a notebook that has not completed against
the ADSim and `gp:m1` IOC path.

## Progress Point: 2026-12-04

### Verified

- Added `oa-campaign/de_3_adsim_flyscan/` with the fly geometry, HDF5
  correlation, virtual-dataset construction, offline tests, README, and notebook.
- The acquisition path has run successfully against ADSim plus `gp:m1`.
- The detector uses continuous acquisition, HDF5 stream mode, `num_capture=0`,
  LZ4 compression, `WaitForPlugins=Yes`, and non-blocking plugin callbacks when
  the IOC exposes `BlockingCallbacks`.
- The synchronous `ophyd.EpicsMotor` readback is monitored in a separate
  `m1_monitor` stream.
- Detector frame timestamps are read from the raw HDF5 file, not from Python-side
  detector monitor timestamps.
- The notebook now completes acquisition and correlation without execution
  errors, and reports raw and selected frame counts.
- The raw HDF5 timestamp epoch differs substantially from the current motor/Bluesky
  timestamp epoch. A temporary acquisition-window midpoint estimate is used for
  `clock_offset` in the notebook.

### Current Observations

- A representative run produced 158 raw frames and 128 selected frames.
- The candidate correlated position range ended near 3.1 while the requested scan
  ended at 5.0, so timestamp calibration and detector-rate/trajectory coverage
  are not yet accepted.
- The detector produced more frames than the requested geometry because the
  requested `period` is not yet fully enforced and validated against the camera's
  actual `AcquirePeriod`.
- Small EPICS readback jitter must not be mistaken for a reverse trajectory.
  The raw interpolated positions are retained for auditability; selection should
  remain based on the chosen phase's raw interpolated position.

### Remaining Work

- Configure and verify the actual camera `AcquireTime` and `AcquirePeriod` from
  the requested scan geometry; report actual HDF5 frame cadence.
- Replace the midpoint clock-offset estimate with a validated calibration method
  that records residuals and rejects inadequate timestamp alignment.
- Record the exact raw HDF5 resource for the current run. Do not select the newest
  file in the directory as a production strategy.
- Validate the HDF5 timestamp dataset, units, epoch, monotonicity, frame count,
  and current-run identity.
- Require the corrected detector timestamp window to cover the requested motor
  interval before accepting the selected result.
- Resolve the selected master-file output directory. It must be written in the
  intended IOC/client-visible result location, not merely beside whichever raw
  file was selected.
- Resolve the selected master-file group name and NeXus layout. The current
  `/entry/flyscan_data` naming/layout is provisional and needs to match the
  intended user-facing convention.
- Integrate the selected result with the apstools `NXWriter` so run metadata,
  motor configuration, scan parameters, calibration values, raw-file provenance,
  and selected-frame metadata are recorded with the Bluesky run.
- Add acceptance checks for raw count, selected count, endpoint coverage,
  position range, actual cadence, and master-file readability through Tiled.

### Resume Notes

Start by fixing the result-file path/group contract and designing the NXWriter
integration. Then return to camera-rate configuration and timestamp calibration.
Keep the raw HDF5 detector file immutable; the selected master should link to it
and record the exact detector timestamp dataset and calibration provenance.
