# Application Note: Perkin-Elmer Area Detector

## Purpose

Use the local ophyd-async Perkin-Elmer driver with the areaDetector
`ADPerkinElmer` IOC. This is an application note, not a runnable notebook. The
focused test verifies detector construction and PV naming; live acquisition
requires the detector IOC and hardware.

## Driver and IOC

The local driver follows the public areaDetector/ADPerkinElmer PV contract. The
underlying driver uses the Windows-only Perkin-Elmer XISL library and supports
Varex/Perkin-Elmer flat-panel detectors. Configure the IOC with the detector
prefix and the `cam1:` driver suffix used by the ophyd-async device.

The driver-specific controls represented locally include:

- `TriggerMode`: `Internal`, `External`, `Free Running`, or `Soft Trigger`
- `PESyncMode`: `DDD Clear`, `DDD No Clear`, `Linewise`, `Framewise`, or `AutoTrigger`
- `PEInitialize`
- `PETrigger`
- `PESkipFrames` and `PENumFramesToSkip`
- `PEFrameBuffIndex` and `PEImageNumber`

## Acquisition Choices

For a single-image operation, use `ImageMode="Single"`, `TriggerMode="Internal"`,
and `PESyncMode="DDD No Clear"`. The `DDD No Clear` mode avoids accepting a
frame that began before acquisition was armed, at the cost of additional
per-frame overhead.

For a sequence, use `ImageMode="Multiple"` and set `NumImages`. For hardware
triggering, use `TriggerMode="External"` and choose `PESyncMode` according to
whether exposure duration follows the trigger period (`Framewise`) or the
configured acquisition time (`DDD No Clear`).

`Soft Trigger` uses `PETrigger` for each exposure. `Free Running` is appropriate
for continuous maximum-rate acquisition, not for precise step-scan timing.

## Data Path

Configure the HDF5 writer with separate IOC and client path roots. Use the
campaign path provider and filename provider, enable LZ4 HDF5 compression, and
register the client-visible resource URI with the application’s Tiled writer.
The Perkin-Elmer driver itself does not provide the HDF5 file parameters; those
come from the standard Area Detector HDF5 plugin.

## Verification Status

The driver construction and trigger-control mapping are tested without hardware.
Live IOC connection, detector initialization, trigger timing, and HDF5 readback
remain untested and may require further changes when the Windows/XISL IOC and
detector are available.
