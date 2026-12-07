"""Load and validate config.toml (ADR-0001 D1).

Structure, types and known keys are checked here; hostnames are normalized and checked when the
plan is compiled (plan.py). Every error carries its key path. Errors of one stage are reported
together: a TOML syntax error alone, then structure and key errors, then hostname errors on a
later run.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SCHEMA = 1
DEFAULT_IDENTIFIER = "local.web-blocker"
DEFAULT_CONFIG_PATH = Path("~/.config/web-blocker/config.toml")

PRESETS = ("adult", "piracy", "social", "streaming", "youtube")
FIREFOX_BROWSERS = ("firefox", "librewolf", "zen")
CHROMIUM_BROWSERS = ("arc", "brave", "chrome", "edge")
DNS_PRESETS = ("cloudflare-family", "none")
IMPORT_CATEGORIES = ("fakenews", "gambling", "porn", "social")  # StevenBlack <cat>-only

_ALLOWED_KEYS: dict[str, tuple[str, ...]] = {
    "": ("schema", "profile", "dns", "layers", "block", "allow", "import"),
    "profile": ("identifier", "display_name"),
    "dns": ("provider",),
    "layers": ("hosts", "firefox", "chromium"),
    "block": ("presets", "domains", "hosts_extra", "urls"),
    "allow": ("domains",),
    "import": ("stevenblack",),
}
_REVERSE_DNS = re.compile(r"^[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$")
_DOH_URL = re.compile(r"^https://[^\s/]+/\S*$")


class ConfigError(ValueError):
    """One or more problems in the config; `errors` lists each with its key path."""

    def __init__(self, errors: list[str]) -> None:
        super().__init__("invalid config:\n  " + "\n  ".join(errors))
        self.errors = errors


@dataclass(frozen=True)
class Config:
    identifier: str
    display_name: str
    dns_provider: str
    hosts: bool
    firefox: tuple[str, ...]
    chromium: tuple[str, ...]
    presets: tuple[str, ...]
    domains: tuple[str, ...]
    hosts_extra: tuple[str, ...]
    urls: tuple[str, ...]
    allow_domains: tuple[str, ...]
    imports: tuple[str, ...] = ()  # StevenBlack categories (hosts layer only)


class _Reader:
    def __init__(self, data: dict[str, Any]) -> None:
        self.data = data
        self.errors: list[str] = []

    def table(self, name: str) -> dict[str, Any]:
        value = self.data.get(name, {})
        if not isinstance(value, dict):
            self.errors.append(f"{name}: must be a table")
            return {}
        return value

    def check_keys(self, prefix: str, table: dict[str, Any]) -> None:
        for key in table:
            if key not in _ALLOWED_KEYS[prefix]:
                path = f"{prefix}.{key}" if prefix else key
                self.errors.append(f"unknown key '{path}'")

    def string(self, table: dict[str, Any], prefix: str, key: str, default: str) -> str:
        value = table.get(key, default)
        if not isinstance(value, str):
            self.errors.append(f"{prefix}.{key}: must be a string")
            return default
        if not value.isprintable():  # it is printed in the steps the user runs (spec 0020)
            self.errors.append(f"{prefix}.{key}: must contain only printable characters")
            return default
        return value

    def boolean(self, table: dict[str, Any], prefix: str, key: str, default: bool) -> bool:
        value = table.get(key, default)
        if not isinstance(value, bool):
            self.errors.append(f"{prefix}.{key}: must be true or false")
            return default
        return value

    def strings(self, table: dict[str, Any], prefix: str, key: str) -> tuple[str, ...]:
        value = table.get(key, [])
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            self.errors.append(f"{prefix}.{key}: must be a list of strings")
            return ()
        return tuple(value)

    def choices(
        self, table: dict[str, Any], prefix: str, key: str, known: tuple[str, ...], what: str
    ) -> tuple[str, ...]:
        values = self.strings(table, prefix, key)
        for v in values:
            if v not in known:
                self.errors.append(
                    f"{prefix}.{key}: unknown {what} '{v}' (known: {', '.join(known)})"
                )
        return values


def parse_config(data: dict[str, Any]) -> Config:
    """Validate a parsed TOML document. Raises ConfigError listing every problem."""
    r = _Reader(data)
    r.check_keys("", data)
    if data.get("schema") != SCHEMA:
        r.errors.append(f"schema: must be {SCHEMA} (got {data.get('schema')!r})")

    profile, dns, layers = r.table("profile"), r.table("dns"), r.table("layers")
    block, allow, imp = r.table("block"), r.table("allow"), r.table("import")
    for name, table in (
        ("profile", profile),
        ("dns", dns),
        ("layers", layers),
        ("block", block),
        ("allow", allow),
        ("import", imp),
    ):
        r.check_keys(name, table)

    identifier = r.string(profile, "profile", "identifier", DEFAULT_IDENTIFIER)
    if not _REVERSE_DNS.fullmatch(identifier):
        r.errors.append(
            f"profile.identifier: must be reverse-DNS like 'local.web-blocker' (got {identifier!r})"
        )
    provider = r.string(dns, "dns", "provider", "none")
    if provider not in DNS_PRESETS and not _DOH_URL.fullmatch(provider):
        r.errors.append(
            f"dns.provider: must be one of {', '.join(DNS_PRESETS)} or an https:// DoH URL"
        )

    cfg = Config(
        identifier=identifier,
        display_name=r.string(profile, "profile", "display_name", "web-blocker"),
        dns_provider=provider,
        hosts=r.boolean(layers, "layers", "hosts", True),
        firefox=r.choices(layers, "layers", "firefox", FIREFOX_BROWSERS, "browser"),
        chromium=r.choices(layers, "layers", "chromium", CHROMIUM_BROWSERS, "browser"),
        presets=r.choices(block, "block", "presets", PRESETS, "preset"),
        domains=r.strings(block, "block", "domains"),
        hosts_extra=r.strings(block, "block", "hosts_extra"),
        urls=r.strings(block, "block", "urls"),
        allow_domains=r.strings(allow, "allow", "domains"),
        imports=r.choices(imp, "import", "stevenblack", IMPORT_CATEGORIES, "category"),
    )
    if r.errors:
        raise ConfigError(r.errors)
    return cfg


def load_config(path: Path) -> Config:
    """Read and validate a config file."""
    try:
        with path.expanduser().open("rb") as f:
            data = tomllib.load(f)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError([f"{path}: {exc}"]) from exc
    return parse_config(data)
