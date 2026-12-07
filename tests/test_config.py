from pathlib import Path
from typing import Any

import pytest

from web_blocker.config import DEFAULT_IDENTIFIER, Config, ConfigError, load_config, parse_config


def errors_of(data: dict[str, Any]) -> list[str]:
    with pytest.raises(ConfigError) as exc:
        parse_config(data)
    return exc.value.errors


def test_minimal_config_uses_safe_defaults() -> None:
    cfg = parse_config({"schema": 1})
    assert cfg == Config(
        identifier=DEFAULT_IDENTIFIER,
        display_name="web-blocker",
        dns_provider="none",
        hosts=True,
        firefox=(),
        chromium=(),
        presets=(),
        domains=(),
        hosts_extra=(),
        urls=(),
        allow_domains=(),
    )


def test_full_config_round_trips() -> None:
    cfg = parse_config(
        {
            "schema": 1,
            "profile": {"identifier": "org.example.blocker", "display_name": "Blocker"},
            "dns": {"provider": "cloudflare-family"},
            "layers": {"hosts": False, "firefox": ["zen", "firefox"], "chromium": ["chrome"]},
            "block": {
                "presets": ["social"],
                "domains": ["example.com"],
                "hosts_extra": ["m.example.com"],
                "urls": ["example.org/path"],
            },
            "allow": {"domains": ["ok.example.com"]},
        }
    )
    assert cfg.identifier == "org.example.blocker"
    assert cfg.dns_provider == "cloudflare-family"
    assert cfg.hosts is False
    assert cfg.firefox == ("zen", "firefox")
    assert cfg.chromium == ("chrome",)
    assert cfg.presets == ("social",)
    assert cfg.allow_domains == ("ok.example.com",)


def test_custom_doh_url_is_accepted() -> None:
    cfg = parse_config({"schema": 1, "dns": {"provider": "https://dns.example/dns-query"}})
    assert cfg.dns_provider == "https://dns.example/dns-query"


@pytest.mark.parametrize(
    ("data", "fragment"),
    [
        ({}, "schema"),
        ({"schema": 2}, "schema"),
        ({"schema": 1, "extra": 1}, "unknown key 'extra'"),
        ({"schema": 1, "block": {"domain": []}}, "unknown key 'block.domain'"),
        ({"schema": 1, "block": {"presets": ["gaming"]}}, "unknown preset 'gaming'"),
        ({"schema": 1, "layers": {"firefox": ["netscape"]}}, "unknown browser 'netscape'"),
        ({"schema": 1, "layers": {"chromium": ["zen"]}}, "unknown browser 'zen'"),
        ({"schema": 1, "layers": {"hosts": "yes"}}, "layers.hosts"),
        ({"schema": 1, "block": {"domains": "example.com"}}, "block.domains"),
        ({"schema": 1, "block": {"domains": [1]}}, "block.domains"),
        ({"schema": 1, "dns": {"provider": "http://dns.example"}}, "dns.provider"),
        ({"schema": 1, "dns": {"provider": "quad9"}}, "dns.provider"),
        ({"schema": 1, "profile": {"identifier": "no dots"}}, "profile.identifier"),
        ({"schema": 1, "profile": {"identifier": "org.example\n"}}, "profile.identifier"),
        ({"schema": 1, "dns": {"provider": "https://dns.example/q\n"}}, "dns.provider"),
    ],
)
def test_invalid_configs_report_the_key(data: dict[str, Any], fragment: str) -> None:
    assert any(fragment in e for e in errors_of(data))


def test_all_errors_are_collected() -> None:
    errors = errors_of({"schema": 1, "extra": 1, "block": {"presets": ["gaming"]}})
    assert len(errors) == 2


def test_load_config_reads_toml(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text('schema = 1\n[block]\ndomains = ["example.com"]\n')
    assert load_config(path).domains == ("example.com",)


def test_load_config_reports_toml_syntax_errors(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text("schema = \n")
    with pytest.raises(ConfigError) as exc:
        load_config(path)
    assert "config.toml" in exc.value.errors[0]


@pytest.mark.parametrize("key", ["display_name", "identifier"])
def test_profile_strings_must_be_printable(key: str) -> None:
    value = "x\n2. /usr/bin/sudo evil" if key == "display_name" else "org.example\x1b[2K"
    errors = errors_of({"schema": 1, "profile": {key: value}})
    assert any(f"profile.{key}" in e and "printable" in e for e in errors)
