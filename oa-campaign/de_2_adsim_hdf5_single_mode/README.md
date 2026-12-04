# ADSim Single-Mode Example

This is the ophyd-async version of the apstools
`de_2_adsim_hdf5_single_mode` example.

## Acquisition Mode

This example demonstrates a different Area Detector operating mode from the
basic and custom-name examples. The camera is configured for `Single` image mode
with one image per trigger, and the HDF5 plugin uses `FileWriteMode="Single"` so
each acquired frame is written to its own LZ4-compressed HDF5 file.

The notebook acquires three frames and checks that the client-visible output
contains three separate HDF5 files. Each completed frame produces a corresponding
external HDF5 resource and datum, with the Area Detector file number included in
the resource URI. In this mode, the local provider follows `FileNumber_RBV` for
completion because `NumCaptured_RBV` is not the single-file completion counter.

The example uses the same detector, path, filename, and Tiled setup as the other
campaign notebooks. Local support is implementation infrastructure: current
upstream ophyd-async does not provide the required per-frame file lifecycle, so
this campaign supplies it to express and exercise the acquisition mode.

## Demonstration

`de_2_adsim_hdf5_single_mode.ipynb` operates the detector as follows:

- creates an ADSim detector with the shared factory;
- configures the camera for one image per trigger;
- configures the HDF5 plugin for one file per frame;
- grants a temporary Tiled server access to the client-visible file root;
- acquires three images through a Bluesky count; and
- checks the resulting per-frame HDF5 resources and files.

## Prerequisites

- An ADSimDetector IOC is running with prefix `ad:`.
- `bluesky`, `ophyd-async`, `tiled`, and `bluesky-tiled-plugins` are installed.
- The client can read files written below the IOC output directory.

The notebook's final live-IOC verification remains the acceptance check for the
per-frame file behavior. Adjust the IOC and client mount paths in the notebook
for another deployment.
