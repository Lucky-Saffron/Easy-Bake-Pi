from wifi_defense import pmf
from wifi_defense.shell import CommandResult, CommandRunner


def test_parse_wpa_status():
    text = "bssid=aa:bb:cc:dd:ee:ff\nssid=HomeNet\nkey_mgmt=SAE\nwpa_state=COMPLETED\n"
    d = pmf.parse_wpa_status(text)
    assert d["ssid"] == "HomeNet"
    assert d["key_mgmt"] == "SAE"
    assert d["wpa_state"] == "COMPLETED"


def test_pmf_active_pmf_field():
    assert pmf.pmf_active_from_wpa_status({"pmf": "2"}) is True
    assert pmf.pmf_active_from_wpa_status({"pmf": "1"}) is True
    assert pmf.pmf_active_from_wpa_status({"pmf": "0"}) is False


def test_pmf_active_sae_means_true():
    assert pmf.pmf_active_from_wpa_status(
        {"key_mgmt": "SAE", "wpa_state": "COMPLETED"}) is True


def test_pmf_active_mfpr_flag():
    assert pmf.pmf_active_from_wpa_status(
        {"key_mgmt": "WPA2-PSK+MFPR"}) is True


def test_pmf_active_inconclusive_returns_none():
    assert pmf.pmf_active_from_wpa_status(
        {"key_mgmt": "WPA2-PSK", "wpa_state": "COMPLETED"}) is None


def test_pmf_active_not_associated_is_false():
    assert pmf.pmf_active_from_wpa_status(
        {"wpa_state": "SCANNING"}) is False


def test_parse_hostapd_conf_ignores_comments():
    text = "# a comment\nssid=Test\nieee80211w=2\n#ieee80211w=0\n"
    conf = pmf.parse_hostapd_conf(text)
    assert conf["ssid"] == "Test"
    assert conf["ieee80211w"] == "2"


def test_pmf_from_hostapd_conf():
    assert pmf.pmf_from_hostapd_conf({"ieee80211w": "2"}) is True
    assert pmf.pmf_from_hostapd_conf({"ieee80211w": "1"}) is True
    assert pmf.pmf_from_hostapd_conf({"ieee80211w": "0"}) is False
    assert pmf.pmf_from_hostapd_conf({}) is None


def test_pmf_status_true_block_and_posture():
    active = pmf.PmfStatus(enforced=True, negotiated=True, detail="x")
    assert active.is_true_block is True
    assert "blocked at the radio" in active.posture_line()

    mitigation = pmf.PmfStatus(enforced=False, negotiated=None, detail="x")
    assert mitigation.is_true_block is False
    assert "MITIGATION ONLY" in mitigation.posture_line()

    requested = pmf.PmfStatus(enforced=True, negotiated=None, detail="x")
    assert "not confirmed" in requested.posture_line()


def test_enforce_client_pmf_issues_three_commands_dry_run():
    runner = CommandRunner(dry_run=True)
    ok = pmf.enforce_client_pmf(runner, "wlan0", network_id="0", required=True)
    assert ok is True
    assert len(runner.history) == 3
    assert runner.history[0] == (
        "wpa_cli", "-i", "wlan0", "set_network", "0", "ieee80211w", "2")


def test_client_pmf_status_parses_runner_output():
    class FakeRunner(CommandRunner):
        def run(self, argv):
            return CommandResult(
                argv=argv, returncode=0,
                stdout="ssid=Net\nkey_mgmt=SAE\nwpa_state=COMPLETED\n")

    status = pmf.client_pmf_status(FakeRunner(), "wlan0", want_enforced=True)
    assert status.negotiated is True
    assert status.enforced is True


def test_client_pmf_status_no_iface():
    status = pmf.client_pmf_status(CommandRunner(dry_run=True), None, True)
    assert status.negotiated is None
    assert "no managed interface" in status.detail


def test_ap_pmf_status_from_conf_text():
    status = pmf.ap_pmf_status(CommandRunner(dry_run=True),
                               "ssid=X\nieee80211w=2\n")
    assert status.enforced is True
    assert status.is_true_block is True
