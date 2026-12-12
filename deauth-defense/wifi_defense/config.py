"""Daemon configuration: load, validate, and supply sane defaults.

Uses stdlib ``configparser`` (INI) so there is no third-party config
dependency. A config file is optional; every field has a default and may be
overridden on the command line.

Example ``deauth-defense.conf``::

    [defense]
    role = auto
    monitor_iface = wlan1mon
    managed_iface = wlan0
    ap_iface = wlan0
    channel = 6
    window_seconds = 10
    rate_threshold = 20
    flag_cooldown_seconds = 15
    reconnect_holdoff_seconds = 20
    blacklist_enabled = true
    dry_run = false
    wpa_ctrl_iface = wlan0
    hostapd_iface = wlan0
    alert_hook =
"""
from __future__ import annotations

import configparser
from dataclasses import dataclass, fields
from typing import Optional

VALID_ROLES = ("auto", "client", "ap")


class ConfigError(ValueError):
    """Raised when a configuration value is invalid."""


@dataclass
class DaemonConfig:
    """All knobs for the defense daemon, with defaults tuned for a Pi rig."""

    # Role of the device being defended.
    role: str = "auto"

    # Interfaces. monitor_iface sees the air (monitor mode). managed_iface is
    # the associated station link (client role). ap_iface is the AP's radio.
    monitor_iface: Optional[str] = None
    managed_iface: Optional[str] = None
    ap_iface: Optional[str] = None

    # Channel the monitor interface is tuned to (for event annotation).
    channel: Optional[int] = None

    # Detection / flagging.
    window_seconds: float = 10.0
    # Deauth/disassoc frames from one source within the window that mark an
    # abnormal flood. Normal roaming/churn is a handful; a flood is dozens+.
    rate_threshold: int = 20
    # Minimum seconds between repeated flags/actions for the same source, so a
    # sustained flood does not spam alerts or thrash countermeasures.
    flag_cooldown_seconds: float = 15.0

    # Countermeasures.
    # Minimum seconds to hold off a reassociation while under attack, so the
    # host does not leak a fresh WPA handshake on every forced reconnect.
    reconnect_holdoff_seconds: float = 20.0
    blacklist_enabled: bool = True

    # Control-socket interface names passed to wpa_cli / hostapd_cli.
    wpa_ctrl_iface: Optional[str] = None
    hostapd_iface: Optional[str] = None

    # Operational.
    dry_run: bool = False
    # Optional shell command run on each flag. The event summary is appended as
    # a single final argument. Empty disables it.
    alert_hook: Optional[str] = None

    def validate(self) -> None:
        if self.role not in VALID_ROLES:
            raise ConfigError(
                f"role must be one of {VALID_ROLES}, got {self.role!r}"
            )
        if self.window_seconds <= 0:
            raise ConfigError("window_seconds must be positive")
        if self.rate_threshold < 1:
            raise ConfigError("rate_threshold must be >= 1")
        if self.flag_cooldown_seconds < 0:
            raise ConfigError("flag_cooldown_seconds must be >= 0")
        if self.reconnect_holdoff_seconds < 0:
            raise ConfigError("reconnect_holdoff_seconds must be >= 0")
        if self.channel is not None and self.channel < 1:
            raise ConfigError("channel must be >= 1")

    # -- loading ------------------------------------------------------------

    @classmethod
    def from_file(cls, path: str) -> "DaemonConfig":
        parser = configparser.ConfigParser()
        read = parser.read(path)
        if not read:
            raise ConfigError(f"could not read config file: {path}")
        section = parser["defense"] if parser.has_section("defense") else {}
        return cls._from_mapping(dict(section))

    @classmethod
    def _from_mapping(cls, data: dict) -> "DaemonConfig":
        cfg = cls()
        type_by_name = {f.name: f.type for f in fields(cls)}
        for key, raw in data.items():
            name = key.strip().lower()
            if name not in type_by_name:
                raise ConfigError(f"unknown config key: {key!r}")
            setattr(cfg, name, _coerce(name, raw))
        cfg.validate()
        return cfg


def _coerce(name: str, raw: str):
    """Coerce an INI string into the field's type."""
    raw = raw.strip()
    bool_fields = {"blacklist_enabled", "dry_run"}
    int_fields = {"rate_threshold", "channel"}
    float_fields = {"window_seconds", "flag_cooldown_seconds",
                    "reconnect_holdoff_seconds"}
    optional_str = {"monitor_iface", "managed_iface", "ap_iface",
                    "wpa_ctrl_iface", "hostapd_iface", "alert_hook"}

    if raw == "" and (name in optional_str or name in int_fields):
        return None
    if name in bool_fields:
        return _to_bool(raw)
    if name in int_fields:
        try:
            return int(raw)
        except ValueError as exc:
            raise ConfigError(f"{name} must be an integer, got {raw!r}") from exc
    if name in float_fields:
        try:
            return float(raw)
        except ValueError as exc:
            raise ConfigError(f"{name} must be a number, got {raw!r}") from exc
    return raw


def _to_bool(raw: str) -> bool:
    low = raw.strip().lower()
    if low in ("1", "true", "yes", "on"):
        return True
    if low in ("0", "false", "no", "off"):
        return False
    raise ConfigError(f"expected a boolean, got {raw!r}")
