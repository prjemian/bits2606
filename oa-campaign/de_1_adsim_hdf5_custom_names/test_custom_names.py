"""Tests for custom Area Detector HDF5 resource naming."""

import asyncio
from pathlib import PurePath
from types import SimpleNamespace

import pytest
from ophyd_async.core import PathInfo
from ophyd_async.core import StreamResourceInfo
from ophyd_async.epics.adcore._data_logic import ADFileWriteMode

from bits2606.devices import area_detector_writers
from bits2606.devices.area_detector_writers import ConfigurableHDFDataLogic
from bits2606.devices.area_detector_writers import reroot_path_uri

# NOTE: This path is host-dependent.
AD_FILE_ROOT = "file://localhost/local/ioc/iocad/"


def test_custom_template_formats_mapped_resource_uri():
    """Format a custom file template after mapping the IOC path."""
    ioc_path = PurePath("/tmp/example")
    client_uri = f"{AD_FILE_ROOT}tmp/example/"
    template = "%s%s_%3.3d.h5"

    file_uri = reroot_path_uri(
        "/tmp/example/2026/10/26",
        str(ioc_path),
        client_uri,
    )
    resource_uri = template % (file_uri, "adsimoa", 8)

    assert resource_uri == (
        f"{AD_FILE_ROOT}tmp/example/2026/10/26/"
        "adsimoa_008.h5"
    )


def test_ioc_path_outside_configured_root_is_rejected():
    """Reject an IOC path that is outside the configured root."""
    with pytest.raises(ValueError, match="is not below root"):
        reroot_path_uri(
            "/other/example",
            "/tmp/example",
            f"{AD_FILE_ROOT}tmp/example/",
        )


def test_prepare_unbounded_configures_custom_writer(monkeypatch):
    """Configure the writer and resource URI for an unbounded HDF stream."""
    template = "%s%s_%3.3d.h5"
    path_info = PathInfo(
        directory_path=PurePath("/tmp/example/2026/10/26"),
        filename="adsimoa",
        directory_uri=f"{AD_FILE_ROOT}tmp/example/",
    )

    class FakeSignal:
        def __init__(self, value=None):
            self.value = value
            self.set_values = []

        async def get_value(self, cached=False):
            return self.value

        async def set(self, value):
            self.set_values.append(value)
            self.value = value

    class FakePathProvider:
        configured_directory_path = PurePath("/tmp/example")

        async def update(self):
            return None

        def __call__(self, datakey_name):
            return path_info

    writer = SimpleNamespace(
        num_frames_chunks=FakeSignal(1),
        file_template=FakeSignal(""),
        file_number=FakeSignal(8),
        chunk_size_auto=FakeSignal(),
        num_extra_dims=FakeSignal(),
        lazy_open=FakeSignal(),
        swmr_mode=FakeSignal(),
        xml_file_name=FakeSignal(),
        compression=FakeSignal(),
        enable_callbacks=FakeSignal(),
        create_directory=FakeSignal(),
        file_path=FakeSignal(),
        file_name=FakeSignal(),
        auto_increment=FakeSignal(),
        file_write_mode=FakeSignal(),
        file_path_exists=FakeSignal(True),
        num_capture=FakeSignal(),
        capture=FakeSignal(),
        num_captured=FakeSignal(),
        flush_now=FakeSignal(),
    )

    async def fake_set_and_wait_for_value(signal, value, wait_for_set_completion):
        await signal.set(value)

    async def fake_get_ndarray_resource_info(**kwargs):
        return StreamResourceInfo(
            data_key="adsimdet-hdf",
            shape=(1, 1024, 1024),
            chunk_shape=(1, 1024, 1024),
            dtype_numpy="|u1",
            parameters={"dataset": "/entry/data/data"},
        )

    monkeypatch.setattr(
        area_detector_writers,
        "set_and_wait_for_value",
        fake_set_and_wait_for_value,
    )
    monkeypatch.setattr(
        area_detector_writers,
        "get_ndarray_resource_info",
        fake_get_ndarray_resource_info,
    )
    monkeypatch.setattr(
        area_detector_writers,
        "get_ndattribute_dtype_source",
        lambda *_args: asyncio.sleep(0, result={}),
    )

    logic = ConfigurableHDFDataLogic(
        array_description=object(),
        path_provider=FakePathProvider(),
        writer=writer,
        file_template=template,
    )
    provider = asyncio.run(logic.prepare_unbounded("adsimdet-hdf"))

    assert writer.file_template.set_values == [template]
    assert writer.compression.set_values == [area_detector_writers.ADCompression.LZ4]
    assert writer.file_path.set_values == ["/tmp/example/2026/10/26/"]
    assert writer.file_name.set_values == ["adsimoa"]
    assert writer.file_write_mode.set_values == [ADFileWriteMode.STREAM]
    assert writer.num_capture.set_values == [0]
    assert writer.capture.set_values == [True]
    assert provider.uri == (
        f"{AD_FILE_ROOT}tmp/example/2026/10/26/adsimoa_008.h5"
    )
    assert provider.resources[0].data_key == "adsimdet-hdf"
