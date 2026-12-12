"""GPS logger: reads gpsd's JSON TPV stream and writes ``gps.jsonl`` (stdlib only)."""

import json
import socket
import time
from pathlib import Path

GPSD_HOST = "127.0.0.1"
GPSD_PORT = 2947
_WATCH = b'?WATCH={"enable":true,"json":true}\n'
_FLUSH_EVERY_S = 1.0


def gpsd_lines(host: str = GPSD_HOST, port: int = GPSD_PORT, timeout_s: float = 1.0):
    """Yield raw JSON lines from gpsd, or ``None`` on a read timeout (so callers can check for stop).

    Raises OSError if gpsd cannot be reached or the connection drops.
    """
    with socket.create_connection((host, port), timeout=timeout_s) as sock:
        sock.sendall(_WATCH)
        buf = b""
        while True:
            try:
                chunk = sock.recv(4096)
            except socket.timeout:
                yield None
                continue
            if not chunk:
                raise OSError("gpsd closed the connection")
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                yield line.decode("utf-8", "replace")


def _record(line: str, now: float) -> dict | None:
    """Turn one gpsd line into a log record, or None if it is not a TPV message."""
    try:
        msg = json.loads(line)
    except ValueError:
        return None
    if not isinstance(msg, dict) or msg.get("class") != "TPV":
        return None
    if msg.get("mode", 0) >= 2 and msg.get("lat") is not None and msg.get("lon") is not None:
        return {"t": now, "lat": msg["lat"], "lon": msg["lon"],
                "speed": msg.get("speed"), "track": msg.get("track"), "fix": True}
    return {"t": now, "fix": False}


def run_gps_logger(out_path: str | Path, stop_event, source_factory=gpsd_lines, retry_s: float = 2.0) -> None:
    """Append one JSON line per gpsd TPV to ``out_path`` until ``stop_event`` is set.

    ``t`` is ``time.time()`` (the IMU logger's clock). Connection errors are retried so a
    missing or restarting gpsd cannot end the walk. ``source_factory`` is injectable for tests.
    """
    with open(out_path, "w", encoding="utf-8") as f:
        last_flush = time.monotonic()
        while not stop_event.is_set():
            try:
                for line in source_factory():
                    if stop_event.is_set():
                        break
                    if line is not None:
                        rec = _record(line, time.time())
                        if rec is not None:
                            f.write(json.dumps(rec) + "\n")
                    if time.monotonic() - last_flush >= _FLUSH_EVERY_S:
                        f.flush()
                        last_flush = time.monotonic()
                else:
                    stop_event.wait(retry_s)  # stream ended cleanly: reconnect
            except OSError:
                f.flush()
                stop_event.wait(retry_s)
        f.flush()
