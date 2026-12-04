# Application Note: Pilatus Area Detector

## Purpose

Use the upstream ophyd-async Pilatus support with a Pilatus areaDetector IOC.
This is an application note, not a runnable notebook. The focused test verifies
construction and trigger-logic selection; live acquisition requires a Pilatus
IOC and detector.

## Upstream Support

Construct the detector with:

- `ophyd_async.epics.adpilatus.PilatusDetector`
- `PilatusDriverIO`
- `PilatusTriggerLogic`
- `PilatusTriggerMode`
- `PilatusReadoutTime`

Select `PilatusReadoutTime.PILATUS2` or `PILATUS3` to match the detector model.
The trigger logic uses the Pilatus armed signal and configures the detector’s
trigger mode for internal, external-edge, or external-level operation.

## Acquisition Choices

Use the detector’s internal trigger mode for ordinary step scans. Use external
edge triggering when an external pulse defines each exposure. Use external level
triggering when the detector should acquire while an external enable signal is
active.

The Pilatus trigger logic accounts for detector readout time when calculating
deadtime. This is the detector-specific behavior that distinguishes the Pilatus
support from a generic Area Detector construction.

## Data Path

Configure the standard HDF5 writer with separate IOC and client path roots,
caller-controlled filename/template providers, and LZ4 compression. Register
the client-visible HDF5 resource URI with the application’s Tiled writer. The
application-note setup should use the same path and writer conventions as the
ADSim examples without requiring a campaign-specific notebook.

## Verification Status

The detector construction and upstream trigger-logic selection are tested
without hardware. Live Pilatus connection, armed-state transitions, triggering,
HDF5 write behavior, and readback remain untested and may require further
changes when a Pilatus IOC and detector are available.
