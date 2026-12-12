"""Thin, injectable wrapper around external commands.

Every privileged action the daemon takes (``iw``, ``wpa_cli``, ``hostapd_cli``,
``ebtables``) goes through a :class:`CommandRunner`. Tests inject a fake runner
so the daemon's decision logic can be exercised with no root and no radio. A
runner in ``dry_run`` mode records intended commands without executing them,
which also backs the daemon's ``--dry-run`` flag.
"""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass, field
from typing import List, Sequence


@dataclass
class CommandResult:
    """Outcome of one command invocation."""

    argv: Sequence[str]
    returncode: int
    stdout: str = ""
    stderr: str = ""
    executed: bool = True  # False when skipped due to dry-run

    @property
    def ok(self) -> bool:
        return self.returncode == 0


class CommandRunner:
    """Runs external commands, or records them when ``dry_run`` is set."""

    def __init__(self, dry_run: bool = False, timeout: float = 10.0):
        self.dry_run = dry_run
        self.timeout = timeout
        self.history: List[Sequence[str]] = []

    def available(self, program: str) -> bool:
        """True if ``program`` is on PATH (always reported in dry-run)."""
        if self.dry_run:
            return True
        return shutil.which(program) is not None

    def run(self, argv: Sequence[str]) -> CommandResult:
        """Run ``argv``. In dry-run, record it and return success without
        executing. Never raises on non-zero exit; inspect ``.returncode``."""
        self.history.append(tuple(argv))
        if self.dry_run:
            return CommandResult(argv=argv, returncode=0, executed=False)
        try:
            proc = subprocess.run(
                list(argv),
                capture_output=True,
                text=True,
                timeout=self.timeout,
                check=False,
            )
        except FileNotFoundError as exc:
            return CommandResult(argv=argv, returncode=127, stderr=str(exc))
        except subprocess.TimeoutExpired as exc:
            return CommandResult(argv=argv, returncode=124, stderr=str(exc))
        return CommandResult(
            argv=argv,
            returncode=proc.returncode,
            stdout=proc.stdout or "",
            stderr=proc.stderr or "",
        )
