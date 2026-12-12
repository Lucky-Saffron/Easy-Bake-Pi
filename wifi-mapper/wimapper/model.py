"""Core immutable data types shared by capture, processing and export."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ImuSample:
    """One IMU reading: acceleration (m/s^2), gyro (rad/s), magnetometer, at Unix time t."""

    t: float
    ax: float
    ay: float
    az: float
    gx: float
    gy: float
    gz: float
    mx: float
    my: float
    mz: float


@dataclass(frozen=True)
class GpsFix:
    """One GPS fix at Unix time t; speed (m/s) and track (degrees) may be missing."""

    t: float
    lat: float
    lon: float
    speed: float | None
    track: float | None
    fix: bool


@dataclass(frozen=True)
class TrajectoryPoint:
    """Walked position in local metres at Unix time t, with heading in radians."""

    t: float
    x: float
    y: float
    heading: float


@dataclass(frozen=True)
class DeviceObservation:
    """One RSSI reading (dBm) of a device at Unix time t."""

    t: float
    rssi: float


@dataclass(frozen=True)
class Device:
    """A wireless device seen during capture; kind is "ap" or "client"."""

    mac: str
    kind: str
    vendor: str
    encryption: str
    channel: int
    ssid: str | None
    associated: tuple[str, ...]
    observations: tuple[DeviceObservation, ...]


@dataclass(frozen=True)
class GeoAnchor:
    """Real-world reference for the local frame: lat/lon, heading in degrees, and whether it is usable."""

    lat: float
    lon: float
    heading_deg: float
    valid: bool


@dataclass(frozen=True)
class DevicePosition:
    """Estimated local position of a device with its uncertainty radius in metres."""

    mac: str
    x: float
    y: float
    uncertainty_m: float
    placed: bool
