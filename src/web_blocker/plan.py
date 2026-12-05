"""Compile a Config into a normalized BlockPlan (ADR-0001 D1). Pure: no I/O beyond presets."""

from __future__ import annotations

import re
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass
from importlib import resources

from web_blocker.config import PRESETS, Config, ConfigError

PRESET_NAMES = PRESETS
_LABEL = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?$")


@dataclass(frozen=True)
class BlockPlan:
    identifier: str
    display_name: str
    dns_provider: str
    hosts: bool
    firefox: tuple[str, ...]
    chromium: tuple[str, ...]
    block_domains: tuple[str, ...]  # browsers: domain + subdomains
    block_urls: tuple[str, ...]  # browsers: host[/path], no scheme
    allow_domains: tuple[str, ...]  # browsers: exceptions; removed from hosts
    hosts_names: tuple[str, ...]  # final exact names for /etc/hosts
    imported_names: tuple[str, ...] = ()  # hosts only, IPv4 lines (spec 0006)


def normalize_host(raw: str) -> str:
    """Lower-case, IDNA-encode and validate a hostname. Raises ValueError."""
    name = raw.strip().rstrip(".").lower()
    try:
        name = name.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise ValueError(f"not a valid hostname: {raw!r}") from exc
    labels = name.split(".")
    if (
        len(name) > 253
        or len(labels) < 2
        or any(len(label) > 63 or not _LABEL.fullmatch(label) for label in labels)
        or labels[-1].isdigit()
    ):
        raise ValueError(f"not a valid hostname: {raw!r}")
    return name


def normalize_url(raw: str) -> str:
    """Normalize a browser URL rule 'host[/path]': host as normalize_host, path kept as given."""
    if "://" in raw:
        raise ValueError(f"URL rule must not include a scheme: {raw!r}")
    host, slash, path = raw.strip().partition("/")
    if any(c.isspace() for c in path):
        raise ValueError(f"URL rule must not contain spaces: {raw!r}")
    return normalize_host(host) + slash + path


def load_preset(name: str) -> dict[str, tuple[str, ...]]:
    text = resources.files("web_blocker.presets").joinpath(f"{name}.toml").read_text("utf-8")
    data = tomllib.loads(text)
    return {key: tuple(data.get(key, [])) for key in ("domains", "hosts_extra", "urls")}


def compile_plan(config: Config, imported: Iterable[str] = ()) -> BlockPlan:
    """Expand presets, merge user lists, normalize, dedupe, sort. Raises ConfigError.

    `imported` are already-normalized names from imports.load_imported.
    """
    errors: list[str] = []
    sources: dict[str, list[tuple[str, str]]] = {"domains": [], "hosts_extra": [], "urls": []}
    for preset in sorted(set(config.presets)):
        for key, values in load_preset(preset).items():
            sources[key] += [(f"presets/{preset}.{key}", v) for v in values]
    sources["domains"] += [("block.domains", v) for v in config.domains]
    sources["hosts_extra"] += [("block.hosts_extra", v) for v in config.hosts_extra]
    sources["urls"] += [("block.urls", v) for v in config.urls]

    def collect(items: list[tuple[str, str]], url: bool = False) -> set[str]:
        out: set[str] = set()
        for where, value in items:
            try:
                out.add(normalize_url(value) if url else normalize_host(value))
            except ValueError as exc:
                errors.append(f"{where}: {exc}")
        return out

    domains = collect(sources["domains"])
    extra = collect(sources["hosts_extra"])
    urls = collect(sources["urls"], url=True)
    allow = collect([("allow.domains", v) for v in config.allow_domains])
    if errors:
        raise ConfigError(errors)

    def allowed(name: str) -> bool:  # an allowed domain keeps its subdomains open too (0013)
        return any(name == a or name.endswith(f".{a}") for a in allow)

    hosts_names = {
        h for h in {h for d in domains for h in (d, f"www.{d}")} | extra if not allowed(h)
    }
    return BlockPlan(
        identifier=config.identifier,
        display_name=config.display_name,
        dns_provider=config.dns_provider,
        hosts=config.hosts,
        firefox=tuple(sorted(set(config.firefox))),
        chromium=tuple(sorted(set(config.chromium))),
        block_domains=tuple(sorted(domains)),
        block_urls=tuple(sorted(urls)),
        allow_domains=tuple(sorted(allow)),
        hosts_names=tuple(sorted(hosts_names)),
        imported_names=tuple(sorted(n for n in set(imported) - hosts_names if not allowed(n))),
    )
