"""Read-only system queries behind a protocol, so tests can fake them (ADR-0001 D2).

Nothing here writes or needs root.
"""

from __future__ import annotations

import plistlib
import subprocess
from pathlib import Path
from typing import Any, Protocol

HOSTS_PATH = Path("/etc/hosts")
MANAGED_PREFS_DIR = Path("/Library/Managed Preferences")  # System scope, world-readable


class Probe(Protocol):
    def read_hosts(self) -> str: ...

    def hosts_flags(self) -> str: ...

    def resolve(self, name: str) -> list[str]: ...

    def managed_prefs(self, bundle_id: str) -> dict[str, Any] | None: ...


class MacProbe:
    """macOS implementation using ls -lO and dscacheutil."""

    def read_hosts(self) -> str:
        return HOSTS_PATH.read_text(encoding="utf-8", errors="replace")

    def hosts_flags(self) -> str:
        out = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["/bin/ls", "-lO", str(HOSTS_PATH)], capture_output=True, text=True, check=True
        ).stdout
        fields = out.split()
        return fields[4] if len(fields) > 4 else ""

    def resolve(self, name: str) -> list[str]:
        out = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["/usr/bin/dscacheutil", "-q", "host", "-a", "name", name],
            capture_output=True,
            text=True,
            check=False,
        ).stdout
        return [
            line.split(":", 1)[1].strip()
            for line in out.splitlines()
            if line.startswith(("ip_address:", "ipv6_address:"))
        ]

    def managed_prefs(self, bundle_id: str) -> dict[str, Any] | None:
        path = MANAGED_PREFS_DIR / f"{bundle_id}.plist"
        try:
            data = plistlib.loads(path.read_bytes())
        except (FileNotFoundError, plistlib.InvalidFileException):
            return None
        return data if isinstance(data, dict) else None
