"""Tests for the kismetdb parser, using a tiny SQLite fixture with Kismet's real columns."""

import json
import sqlite3

from wimapper.process.kismet_parse import load_devices

AP = "AA:BB:CC:00:00:01"
CLIENT = "11:22:33:00:00:02"


def _build(path):
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE devices (first_time INT, last_time INT, devkey TEXT, "
                "phyname TEXT, devmac TEXT, type TEXT, device BLOB)")
    con.execute("CREATE TABLE packets (ts_sec INT, ts_usec INT, phyname TEXT, "
                "sourcemac TEXT, destmac TEXT, signal INT)")
    ap = {
        "kismet.device.base.macaddr": AP, "kismet.device.base.type": "Wi-Fi AP",
        "kismet.device.base.crypt": "WPA2-PSK", "kismet.device.base.channel": "6",
        "kismet.device.base.manuf": "Acme",
        "dot11.device.last_beaconed_ssid_record": {"dot11.advertisedssid.ssid": "OfficeNet"},
    }
    cl = {
        "kismet.device.base.macaddr": CLIENT, "kismet.device.base.type": "Wi-Fi Client",
        "kismet.device.base.crypt": "", "kismet.device.base.channel": "6",
        "kismet.device.base.manuf": "Phoneco", "dot11.device.last_bssid": AP,
    }
    for mac, d in ((AP, ap), (CLIENT, cl)):
        con.execute("INSERT INTO devices VALUES (0,0,?,?,?,?,?)",
                    ("k" + mac, "IEEE802.11", mac, d["kismet.device.base.type"], json.dumps(d)))
    # Inserted out of time order to prove sorting.
    for mac, rows in ((AP, [(102, 500000, -60), (100, 0, -70), (101, 250000, -65)]),
                      (CLIENT, [(100, 0, -80), (101, 0, -75), (102, 0, -78)])):
        for s, u, sig in rows:
            con.execute("INSERT INTO packets VALUES (?,?,?,?,?,?)", (s, u, "IEEE802.11", mac, "", sig))
    con.commit()
    con.close()


def test_load_devices_groups_observations_by_mac(tmp_path):
    db = tmp_path / "mini.kismet"
    _build(db)
    devs = {d.mac: d for d in load_devices(db)}
    assert len(devs) == 2
    ap, cl = devs[AP], devs[CLIENT]
    assert (ap.kind, ap.encryption, ap.channel, ap.ssid, ap.vendor) == ("ap", "WPA2", 6, "OfficeNet", "Acme")
    assert [(o.t, o.rssi) for o in ap.observations] == [(100.0, -70.0), (101.25, -65.0), (102.5, -60.0)]
    assert cl.kind == "client" and cl.encryption == "open" and cl.ssid is None
    assert cl.associated == (AP,) and len(cl.observations) == 3


def test_device_without_packets_is_kept(tmp_path):
    db = tmp_path / "mini.kismet"
    _build(db)
    con = sqlite3.connect(db)
    con.execute("DELETE FROM packets WHERE sourcemac = ?", (CLIENT,))
    con.commit()
    con.close()
    cl = {d.mac: d for d in load_devices(db)}[CLIENT]
    assert cl.observations == ()


def test_corrupt_device_json_does_not_crash(tmp_path):
    db = tmp_path / "mini.kismet"
    _build(db)
    con = sqlite3.connect(db)
    bad = "DE:AD:BE:EF:00:01"
    con.execute("INSERT INTO devices VALUES (0,0,'kbad','IEEE802.11',?,'',?)", (bad, b"\xff\x00not json"))
    con.execute("INSERT INTO devices VALUES (0,0,'kbad2','IEEE802.11','','',?)", ("{garbage",))
    con.commit()
    con.close()
    devs = {d.mac: d for d in load_devices(db)}
    assert bad in devs and devs[bad].kind == "client"  # kept via devmac
    assert len(devs) == 3  # the corrupt row with no MAC is skipped


def test_device_without_mac_skipped_and_null_sourcemac_ignored(tmp_path):
    db = tmp_path / "mini.kismet"
    _build(db)
    con = sqlite3.connect(db)
    con.execute("INSERT INTO devices VALUES (0,0,'knomac','IEEE802.11','','',?)",
                (json.dumps({"kismet.device.base.type": "Wi-Fi AP"}),))
    con.execute("INSERT INTO devices VALUES (0,0,'knull','IEEE802.11',NULL,'',NULL)")
    con.execute("INSERT INTO packets VALUES (100,0,'IEEE802.11',NULL,'',-50)")
    con.execute("INSERT INTO packets VALUES (100,0,'IEEE802.11','',  '',-50)")
    con.commit()
    con.close()
    devs = load_devices(db)
    assert sorted(d.mac for d in devs) == sorted([AP, CLIENT])
    assert all(len(d.observations) == 3 for d in devs)
