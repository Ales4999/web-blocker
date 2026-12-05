"""StevenBlack/hosts category import for the hosts layer (spec 0006, D-23).

The source is pinned to a release tag and each file to a sha256; bumping either is a reviewed PR.
Only `update` touches the network; everything else reads the verified cache, so `apply` is offline.
"""

from __future__ import annotations

import hashlib
import os
import urllib.request
from collections.abc import Callable, Iterable
from pathlib import Path

from web_blocker.plan import normalize_host

STEVENBLACK_TAG = "3.16.135"
PINS: dict[str, str] = {
    "fakenews": "bbe41231f3509c36bc75c741fefe80822fbf0cf70dba979c83792482bebd04af",
    "gambling": "27de8708fd7ab0f490b6df526f65617002d0d8e6aa8fe164e991e005fd6a298c",
    "porn": "50ccaa31174033cd2f0adc2720667a5fc923004f388147fd7dd1ba6ad5c9508f",
    "social": "636d8322196a411970fb6d65f50e04f5f49b98fe54da6bc6b259e34b46467a00",
}
TIMEOUT = 30
MAX_BYTES = 32 * 1024 * 1024

Fetcher = Callable[[str], bytes]


class ImportFailed(Exception):
    """An import could not be fetched, verified or loaded."""


def url(category: str) -> str:
    return (
        f"https://raw.githubusercontent.com/StevenBlack/hosts/{STEVENBLACK_TAG}"
        f"/alternates/{category}-only/hosts"
    )


def default_cache_dir() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "web-blocker" / "stevenblack" / STEVENBLACK_TAG


def fetch_https(address: str) -> bytes:
    if not address.startswith("https://"):
        raise ImportFailed(f"refusing non-https URL: {address}")
    with urllib.request.urlopen(address, timeout=TIMEOUT) as resp:  # noqa: S310 - https only
        data: bytes = resp.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ImportFailed(f"{address}: larger than {MAX_BYTES} bytes")
    return data


def _check(category: str, data: bytes) -> None:
    got, want = hashlib.sha256(data).hexdigest(), PINS[category]
    if got != want:
        raise ImportFailed(f"{category}: sha256 {got} does not match pin {want}")


def update(categories: Iterable[str], cache: Path, fetch: Fetcher) -> list[str]:
    """Download and verify each category, then write it to the cache. Returns one line each."""
    done: list[tuple[str, bytes]] = []
    for category in categories:
        try:
            data = fetch(url(category))
        except OSError as exc:
            raise ImportFailed(f"{category}: download failed: {exc}") from exc
        _check(category, data)
        done.append((category, data))
    cache.mkdir(parents=True, exist_ok=True)
    report = []
    for category, data in done:
        tmp = cache / f".{category}.hosts.tmp"
        tmp.write_bytes(data)
        tmp.replace(cache / f"{category}.hosts")
        names, skipped = parse_hosts(data.decode("utf-8", errors="replace"))
        report.append(f"{category}: {len(names)} names ({skipped} skipped) @ {STEVENBLACK_TAG}")
    return report


def parse_hosts(text: str) -> tuple[set[str], int]:
    """Names from `0.0.0.0 <name>` lines; invalid names are skipped and counted."""
    names: set[str] = set()
    skipped = 0
    for line in text.splitlines():
        fields = line.split("#", 1)[0].split()
        if len(fields) != 2 or fields[0] != "0.0.0.0":  # noqa: S104 - parsed, never bound
            continue
        try:
            names.add(normalize_host(fields[1]))
        except ValueError:
            skipped += 1
    return names, skipped


def load_imported(categories: Iterable[str], cache: Path) -> tuple[set[str], int]:
    """Union of the cached, pin-verified categories. Raises ImportFailed."""
    names: set[str] = set()
    skipped = 0
    for category in categories:
        path = cache / f"{category}.hosts"
        hint = "run `web-blocker import update`"
        try:
            data = path.read_bytes()
        except OSError as exc:
            raise ImportFailed(f"{category}: not in cache ({path}); {hint}") from exc
        try:
            _check(category, data)
        except ImportFailed as exc:
            raise ImportFailed(f"{exc}; cache changed, {hint}") from exc
        got, bad = parse_hosts(data.decode("utf-8", errors="replace"))
        names |= got
        skipped += bad
    return names, skipped
