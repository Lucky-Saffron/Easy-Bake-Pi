"""Command-line entry point for the deauthentication defense daemon.

    python3 -m wifi_defense --role auto --monitor-iface wlan1mon \
        --managed-iface wlan0 --dry-run

Run as root for the live sniff loop (monitor mode + wpa_cli/hostapd_cli/
ebtables). ``--dry-run`` logs every intended countermeasure without executing
it, so the detection/decision path can be validated safely on real traffic.
"""
from __future__ import annotations

import argparse
import logging
import sys
from typing import Optional

from .config import ConfigError, DaemonConfig
from .daemon import DeauthDefenseDaemon
from .pmf import (PmfStatus, ap_pmf_status, client_pmf_status)
from .shell import CommandRunner


def build_config(args: argparse.Namespace) -> DaemonConfig:
    cfg = DaemonConfig.from_file(args.config) if args.config else DaemonConfig()
    # CLI overrides (only when provided).
    for name in ("role", "monitor_iface", "managed_iface", "ap_iface",
                 "channel", "wpa_ctrl_iface", "hostapd_iface", "alert_hook"):
        val = getattr(args, name)
        if val is not None:
            setattr(cfg, name, val)
    if args.rate_threshold is not None:
        cfg.rate_threshold = args.rate_threshold
    if args.window_seconds is not None:
        cfg.window_seconds = args.window_seconds
    if args.dry_run:
        cfg.dry_run = True
    cfg.validate()
    return cfg


def determine_pmf(cfg: DaemonConfig, runner: CommandRunner) -> PmfStatus:
    """Best-effort PMF posture for the configured role."""
    role = cfg.role
    if role == "auto":
        role = "ap" if cfg.ap_iface else "client"
    if role == "ap":
        text: Optional[str] = None
        return ap_pmf_status(runner, text)  # conf text wiring left to deploy
    return client_pmf_status(runner, cfg.wpa_ctrl_iface or cfg.managed_iface,
                             want_enforced=True)


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="wifi_defense",
        description="Always-on deauthentication defense daemon "
                    "(authorized defensive use only).")
    p.add_argument("--config", help="path to deauth-defense.conf")
    p.add_argument("--role", choices=("auto", "client", "ap"),
                   help="device role (default: auto)")
    p.add_argument("--monitor-iface", dest="monitor_iface",
                   help="monitor-mode interface for sniffing")
    p.add_argument("--managed-iface", dest="managed_iface",
                   help="associated station interface (client role)")
    p.add_argument("--ap-iface", dest="ap_iface",
                   help="AP radio interface (ap role)")
    p.add_argument("--channel", type=int, help="channel the monitor iface is on")
    p.add_argument("--wpa-ctrl-iface", dest="wpa_ctrl_iface",
                   help="interface name for wpa_cli")
    p.add_argument("--hostapd-iface", dest="hostapd_iface",
                   help="interface name for hostapd_cli")
    p.add_argument("--rate-threshold", dest="rate_threshold", type=int,
                   help="deauths within the window that mark a flood")
    p.add_argument("--window-seconds", dest="window_seconds", type=float,
                   help="sliding window length in seconds")
    p.add_argument("--alert-hook", dest="alert_hook",
                   help="shell command run on each flag")
    p.add_argument("--dry-run", action="store_true",
                   help="log intended actions without executing them")
    p.add_argument("--verbose", "-v", action="store_true")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        cfg = build_config(args)
    except ConfigError as exc:
        print(f"configuration error: {exc}", file=sys.stderr)
        return 2

    runner = CommandRunner(dry_run=cfg.dry_run)
    pmf = determine_pmf(cfg, runner)
    daemon = DeauthDefenseDaemon(cfg, runner=runner, pmf_status=pmf)
    daemon.set_pmf_status(pmf)
    logging.getLogger("wifi_defense").info(
        "role=%s dry_run=%s; %s",
        cfg.role, cfg.dry_run, daemon.describe_posture())
    try:
        daemon.run()
    except KeyboardInterrupt:
        return 0
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
