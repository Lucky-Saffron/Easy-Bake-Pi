"""Tests for the WiMapper core data model."""

import dataclasses

import pytest

from wimapper.model import Device, DeviceObservation


def test_device_defaults_and_fields():
    """A Device holds its fields and is immutable."""
    dev = Device(
        mac="aa:bb:cc:dd:ee:ff",
        kind="ap",
        vendor="ExampleCo",
        encryption="WPA2",
        channel=6,
        ssid="office",
        associated=(),
        observations=(DeviceObservation(t=1.0, rssi=-60.0),),
    )
    assert dev.kind == "ap"
    assert len(dev.observations) == 1
    with pytest.raises(dataclasses.FrozenInstanceError):
        dev.mac = "x"
