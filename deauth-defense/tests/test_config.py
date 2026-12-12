import textwrap

import pytest

from wifi_defense.config import ConfigError, DaemonConfig


def test_defaults_are_valid():
    cfg = DaemonConfig()
    cfg.validate()  # must not raise
    assert cfg.role == "auto"
    assert cfg.rate_threshold >= 1
    assert cfg.window_seconds > 0


def test_from_mapping_coerces_types():
    cfg = DaemonConfig._from_mapping({
        "role": "client",
        "rate_threshold": "30",
        "window_seconds": "5",
        "channel": "6",
        "blacklist_enabled": "false",
        "dry_run": "yes",
        "monitor_iface": "wlan1mon",
        "alert_hook": "",
    })
    assert cfg.role == "client"
    assert cfg.rate_threshold == 30
    assert cfg.window_seconds == 5.0
    assert cfg.channel == 6
    assert cfg.blacklist_enabled is False
    assert cfg.dry_run is True
    assert cfg.monitor_iface == "wlan1mon"
    assert cfg.alert_hook is None  # empty optional -> None


def test_unknown_key_rejected():
    with pytest.raises(ConfigError):
        DaemonConfig._from_mapping({"bogus": "1"})


def test_invalid_role_rejected():
    with pytest.raises(ConfigError):
        DaemonConfig._from_mapping({"role": "router"})


def test_bad_integer_rejected():
    with pytest.raises(ConfigError):
        DaemonConfig._from_mapping({"rate_threshold": "lots"})


def test_bad_bool_rejected():
    with pytest.raises(ConfigError):
        DaemonConfig._from_mapping({"dry_run": "maybe"})


@pytest.mark.parametrize("field,value", [
    ("window_seconds", 0),
    ("rate_threshold", 0),
    ("reconnect_holdoff_seconds", -1),
    ("channel", 0),
])
def test_validate_catches_out_of_range(field, value):
    cfg = DaemonConfig()
    setattr(cfg, field, value)
    with pytest.raises(ConfigError):
        cfg.validate()


def test_from_file(tmp_path):
    p = tmp_path / "d.conf"
    p.write_text(textwrap.dedent("""
        [defense]
        role = ap
        ap_iface = wlan0
        rate_threshold = 50
    """))
    cfg = DaemonConfig.from_file(str(p))
    assert cfg.role == "ap"
    assert cfg.ap_iface == "wlan0"
    assert cfg.rate_threshold == 50


def test_from_file_missing_raises():
    with pytest.raises(ConfigError):
        DaemonConfig.from_file("/nonexistent/path.conf")
