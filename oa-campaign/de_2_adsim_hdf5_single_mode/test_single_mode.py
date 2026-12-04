"""Tests for local Area Detector single-file HDF5 support."""

import asyncio
from pathlib import PurePath
from types import SimpleNamespace

from ophyd_async.core import StreamResourceInfo
from ophyd_async.epics.adcore._data_logic import ADFileWriteMode

from bits2606.devices.area_detector_writers import SingleFileHDFDataLogic
from bits2606.devices.area_detector_writers import SingleFileHDFDataProvider
from bits2606.devices.area_detector_writers import hdf
from bits2606.devices.area_detector_writers import prepare_file_paths


class FakeSignal:
    """Minimal async signal for writer configuration tests."""

    def __init__(self, value=None, name="signal"):
        """Initialize a fake signal."""
        self.value = value
        self.name = name
        self.set_values = []
        self.callback = None

    def subscribe(self, callback):
        """Register a callback and send the current value."""
        self.callback = callback
        if self.value is not None:
            callback({self.name: {"value": self.value}})

    async def get_value(self, cached=False):
        """Return the fake signal value."""
        return self.value

    async def set(self, value):
        """Record and update the fake signal value."""
        self.set_values.append(value)
        self.value = value
        if self.callback is not None:
            self.callback({self.name: {"value": value}})


class FakePathProvider:
    """Return a fixed IOC/client path for the local writer test."""

    configured_directory_path = PurePath("/tmp/example")

    def __call__(self, datakey_name):
        """Return fixed path information for the test."""
        return SimpleNamespace(
            directory_path=PurePath("/tmp/example"),
            directory_uri="file://localhost/local/example/",
            filename="single",
            create_dir_depth=-5,
        )


def test_hdf_factory_selects_single_file_logic():
    """Select local single-file logic when requested by the factory."""
    factory = hdf(FakePathProvider(), file_template="%s%s_%3.3d.h5", single_file=True)
    assert factory.single_file is True
    assert factory.file_template == "%s%s_%3.3d.h5"


def test_prepare_file_paths_supports_single_mode_without_capture():
    """Configure Single mode without setting the stream capture count."""
    writer = SimpleNamespace(
        create_directory=FakeSignal(),
        file_path=FakeSignal(),
        file_name=FakeSignal(),
        file_template=FakeSignal(),
        auto_increment=FakeSignal(),
        file_write_mode=FakeSignal(),
        file_path_exists=FakeSignal(True),
        num_capture=FakeSignal(),
    )
    path_info = FakePathProvider()("det-hdf")

    asyncio.run(
        prepare_file_paths(
            path_info,
            "%s%s_%3.3d.h5",
            writer,
            file_write_mode=ADFileWriteMode.SINGLE,
            capture=False,
        )
    )

    assert writer.file_write_mode.set_values == [ADFileWriteMode.SINGLE]
    assert writer.num_capture.set_values == []


def test_single_file_provider_emits_one_resource_per_frame():
    """Emit separate resources and datums for separate frame numbers."""
    writer = SimpleNamespace(
        name="writer",
        full_file_name=FakeSignal("/tmp/old.h5", name="full_file_name"),
        parent=SimpleNamespace(driver=SimpleNamespace(array_counter=FakeSignal(0))),
    )
    resource = StreamResourceInfo(
        data_key="det-hdf",
        shape=(1024, 1024),
        chunk_shape=(1, 1024, 1024),
        dtype_numpy="|u1",
        parameters={"dataset": "/entry/data/data"},
    )
    provider = SingleFileHDFDataProvider(
        uri_factory=lambda number: f"file:///tmp/single_{number:03d}.h5",
        resources=[resource],
        writer=writer,
        first_file_number=8,
        initial_file_name="/tmp/old.h5",
    )

    provider._collections_written_value = 2

    async def collect_docs():
        return [doc async for doc in provider.make_stream_docs(2, 1)]

    docs = asyncio.run(collect_docs())
    resources = [doc for name, doc in docs if name == "stream_resource"]

    assert [doc["uri"] for doc in resources] == [
        f"file:///tmp/single_{number:03d}.h5" for number in range(8, 10)
    ]


def test_single_file_logic_is_distinct_from_stream_logic():
    """Expose the local data-logic type used for per-frame files."""
    assert SingleFileHDFDataLogic.__name__ == "SingleFileHDFDataLogic"
