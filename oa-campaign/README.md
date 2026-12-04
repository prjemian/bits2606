# Ophyd-Async Area Detector Campaign

This directory is a working area for creating ophyd-async versions of the
area-detector examples from the apstools documentation. The campaign
emphasizes how to configure different detector drivers, plugins, writers,
paths, filenames, and triggering modes. A simple shared factory supplies the
common construction mechanism; it is an implementation detail of the demos,
not the subject of the campaign.

The directory name intentionally contains a hyphen. Its contents are demos,
experiments, and supporting modules for this campaign; they are not a Python
package and must not become an importable dependency of another project.

## Goals

- Recreate the behavior demonstrated by each apstools example using the
  current upstream `ophyd-async` interfaces where practical.
- Add small, local support modules only when an example needs behavior that is
  not supplied upstream.
- Keep each example independently runnable and easy to compare with its
  apstools source notebook or guide.
- Record detector, writer, plugin, path, and triggering assumptions next to
  the example that uses them.
- Verify examples against the available EPICS Area Detector IOCs when
  possible, including the ADSimDetector IOC with prefix `ad:`.

## Examples

Work through these examples one at a time:

- `de_0_adsim_hdf5_basic`
- `de_1_adsim_hdf5_custom_names`
- `de_2_adsim_hdf5_single_mode`
- `de_ad_pe`
- `de_ad_pilatus`

Each example may receive a notebook, a Python companion module, and focused
support code in its own subdirectory. Use names derived from the source
example so the relationship remains obvious.

## Starting Points

Upstream `ophyd-async` currently provides useful building blocks including:

- `ophyd_async.epics.adsimdetector.SimDetector`
- `ophyd_async.epics.adpilatus.PilatusDetector`
- `ophyd_async.epics.adcore.AreaDetector`
- `ophyd_async.epics.adcore.SingleTriggerDetector`
- `ophyd_async.epics.adcore.ADHDFWriter`
- `ophyd_async.epics.adcore.ADJPEGWriter`
- `ophyd_async.epics.adcore.ADTIFFWriter`
- Area Detector path and filename providers from `ophyd_async.core`

The shared area-detector factory and local writer modules may be used as
implementation details when they provide capabilities needed by a demo, such
as configurable file templates or IOC-to-client path mapping. Example
narratives should focus on detector configuration and observed behavior, not
on the factory internals. Production device code should remain outside this
campaign directory unless a separate change explicitly promotes support.

## Evaluation Summary

This table records the initial assessment of how closely each apstools example
can be reproduced with the upstream `ophyd-async` offerings and the shared
factory.

| Example | Feasibility | Notes |
| --- | --- | --- |
| `de_0_adsim_hdf5_basic` | Yes | Use `ad_creator_async()` with the ADSim driver, `image1:` plugin, HDF5 writer, and separate IOC/client path roots. Implemented and verified. |
| `de_1_adsim_hdf5_custom_names` | Yes, with adaptation | Use custom filename/path providers and a configurable HDF5 file template. Exact legacy EPICS filename-template behavior may require the local configurable writer. |
| `de_2_adsim_hdf5_single_mode` | Yes | Demonstrates single-image camera operation and one-file-per-frame HDF5 output with local support for the required acquisition mode. |
| `de_ad_pe` | Driver and application note prepared; hardware untested | Local driver follows the public areaDetector/ADPerkinElmer PV contract. The Windows/XISL IOC is unavailable for live testing. |
| `de_ad_pilatus` | Driver and application note prepared; hardware untested | Use upstream `PilatusDetector`, `PilatusDriverIO`, and `PilatusTriggerLogic` with campaign paths, writer, and LZ4 configuration. |

The campaign should use these upstream components where appropriate:

- `ophyd_async.epics.adsimdetector.SimDetector`
- `ophyd_async.epics.adpilatus.PilatusDetector`
- `ophyd_async.epics.adcore.AreaDetector`
- `ophyd_async.epics.adcore.SingleTriggerDetector`
- `ophyd_async.epics.adcore.ADHDFWriter`
- `ophyd_async.epics.adcore.ADJPEGWriter`
- `ophyd_async.epics.adcore.ADTIFFWriter`
- Area Detector path and filename providers from `ophyd_async.core`

## Checklist

- [x] Create the campaign directory and this README.
- [x] Implement `de_0_adsim_hdf5_basic` with upstream ADSim and HDF5 support.
- [x] Verify basic acquisition, HDF5 resources, and image readback.
- [x] Implement `de_1_adsim_hdf5_custom_names` with caller-controlled path,
      filename, and HDF5 file template configuration.
- [x] Verify caller-controlled filenames and file-template behavior through the
      notebook's live-style acquisition checks and focused path/template tests.
- [x] Demonstrate `de_2_adsim_hdf5_single_mode`: operate the camera and HDF5
      plugin in single-image, single-file-per-frame mode. Add local support only
      where the upstream interfaces cannot provide that acquisition behavior.
- [x] Verify the single-mode acquisition behavior and one-file-per-frame HDF5
      readback against the ADSim IOC.
- [x] Prepare `de_ad_pe` with a local driver matching the public
      areaDetector/ADPerkinElmer PV contract and an application note.
- [x] Prepare `de_ad_pilatus` with the upstream Pilatus driver and trigger logic
      and an application note.
- [x] Add focused tests or executable smoke checks for each completed example.
      Hardware-specific live checks remain pending where IOCs are not available.
- [x] Record IOC requirements, environment assumptions, and known limitations
      in each example README or application note.
- [x] Review the campaign for accidental imports from the hyphenated directory;
      no such imports were found.
- [ ] Locate and compare the original 3-ID-C development material
      (`flyscan_3idc.ipynb`, `flyscan_3idc.py`, and tests in the flyscan sandbox)
      with the current `flyscan_3idc.py` implementation and the 6-ID-B source.
      Treat the sandbox material as potentially stale. The HDF5 file-store
      pattern uses unbounded capture (`num_capture=0`), with continuous
      acquisition, capture arming, explicit stop, drain, and file flush around
      the fly trajectory. Add the corresponding ophyd-async test case for
      area-detector frame collection used by fly scans; distinguish this from
      the 3-ID-C ADSim diagnostic's bounded `num_capture` safety limit.

## Working Conventions

- Approach the examples in the listed order.
- Prefer upstream `ophyd-async` classes over reimplementing equivalent logic.
- Keep demo-specific code local to the example directory.
- Use explicit path providers for IOC write paths and client read paths.
- Do not add `oa-campaign` to the package source tree or import it from
  production modules.
- Mark a checklist item complete only after the corresponding demo has been
  run or its limitation has been documented.
