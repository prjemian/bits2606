# ADSim HDF5 Custom Names Example

This is the ophyd-async version of the apstools
`de_1_adsim_hdf5_custom_names` example.

## What It Demonstrates

The example creates an ADSim detector with `ad_creator_async()` and controls the
Area Detector HDF5 writer through caller-supplied configuration:

- IOC write root: `/tmp`
- Client read root: `/local/ioc/iocad/tmp`
- HDF5 filename: `adsimoa`
- HDF5 template: `%s%s_%3.3d.h5`

The IOC and client roots are intentionally different paths to the same mounted
files. The path provider maps the IOC path into a client-visible `file://` URI;
it does not require the client to see the IOC's path directly.

## Acquisition

The notebook connects the detector, starts a temporary Tiled server with
`CLIENT_FILE_ROOT` configured as readable storage, and runs a five-frame Bluesky
count. The HDF5 writer uses Area Detector stream mode, so the frames are stored
in one HDF5 resource. The generated resource URI is expected to resolve to a
client-visible file with the caller-controlled name and template, including the
file number. The temporary server is intentional: it retains local filesystem
access to the IOC-mounted files without depending on the separately configured
production Tiled server.

Open `de_1_adsim_hdf5_custom_names.ipynb` for the complete demonstration. The
notebook verifies the run metadata, external resource URI, client-visible file
path, and file existence after acquisition.

## Prerequisites

- An ADSimDetector IOC is running with prefix `ad:`.
- `bluesky`, `ophyd-async`, `tiled`, and `bluesky-tiled-plugins` are installed.
- The client can read files written below the IOC's output directory.

Adjust `IOC_MOUNT_PATH`, `BLUESKY_MOUNT_PATH`, and the file template in the
notebook when the IOC uses different mounts.

## Verification

The focused test in `test_custom_names.py` verifies the path-root mapping and
custom three-field Area Detector template without requiring a live IOC. The
notebook supplies the live end-to-end verification: it checks that the requested
filename and template produce the expected client-visible HDF5 resource and that
the resulting file exists. Direct HDF5 dataset-content checks can be added when
the live IOC environment is available.

The custom template is supplied to the writer's `FileTemplate` configuration,
and the notebook explicitly selects LZ4 HDF5 compression. This reproduces the
caller-visible naming behavior, but does not claim to reproduce every legacy
EPICS template edge case.
