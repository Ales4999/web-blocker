import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from web_blocker import imports
from web_blocker.cli import Env, main
from web_blocker.config import IMPORT_CATEGORIES, ConfigError, load_config, parse_config
from web_blocker.imports import (
    STEVENBLACK_TAG,
    ImportFailed,
    default_cache_dir,
    load_imported,
    parse_hosts,
    update,
    url,
)
from web_blocker.layers.hosts import APPLIER, BLOCK_FILE, MAX_LINES, HostsLayer, block_lines
from web_blocker.plan import compile_plan

PORN = b"""# Title: StevenBlack/hosts (porn-only)
127.0.0.1 localhost
::1 localhost
0.0.0.0 0.0.0.0
0.0.0.0 bad.example
0.0.0.0 Good.Example   # trailing comment
0.0.0.0 under_score.example.com
0.0.0.0 music.youtube.com
0.0.0.0 d.com

0.0.0.0 good.example
"""
GAMBLING = b"0.0.0.0 bet.example\n"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@pytest.fixture
def pins(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    fake = {"porn": sha(PORN), "gambling": sha(GAMBLING)}
    monkeypatch.setattr(imports, "PINS", fake)
    return fake


@dataclass
class FakeFetch:
    files: dict[str, bytes]
    calls: list[str] = field(default_factory=list)

    def __call__(self, address: str) -> bytes:
        self.calls.append(address)
        return self.files[address]


def fetch_ok() -> FakeFetch:
    return FakeFetch({url("porn"): PORN, url("gambling"): GAMBLING})


# --- pins and urls ---


def test_pins_cover_every_category_at_a_release_tag() -> None:
    assert set(imports.PINS) == set(IMPORT_CATEGORIES)
    assert all(re.fullmatch(r"[0-9a-f]{64}", h) for h in imports.PINS.values())
    assert re.fullmatch(r"\d+\.\d+\.\d+", STEVENBLACK_TAG)


def test_url_is_pinned_https() -> None:
    assert url("porn") == (
        f"https://raw.githubusercontent.com/StevenBlack/hosts/{STEVENBLACK_TAG}"
        "/alternates/porn-only/hosts"
    )


def test_default_cache_dir_honors_xdg(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    assert default_cache_dir() == tmp_path / "web-blocker" / "stevenblack" / STEVENBLACK_TAG


# --- parsing ---


def test_parse_keeps_valid_names_and_counts_skipped() -> None:
    names, skipped = parse_hosts(PORN.decode())
    assert names == {"bad.example", "good.example", "music.youtube.com", "d.com"}
    assert skipped == 2  # 0.0.0.0, under_score


# --- config ---


def test_config_accepts_import_categories() -> None:
    cfg = parse_config({"schema": 1, "import": {"stevenblack": ["porn", "gambling"]}})
    assert cfg.imports == ("porn", "gambling")


def test_config_rejects_unknown_category() -> None:
    with pytest.raises(ConfigError, match="import.stevenblack: unknown category 'ads'"):
        parse_config({"schema": 1, "import": {"stevenblack": ["ads"]}})


# --- update and cache ---


def test_update_writes_cache_when_hash_matches(tmp_path: Path, pins: dict[str, str]) -> None:
    fetch = fetch_ok()
    update(("porn", "gambling"), tmp_path, fetch)
    assert (tmp_path / "porn.hosts").read_bytes() == PORN
    assert (tmp_path / "gambling.hosts").read_bytes() == GAMBLING
    assert fetch.calls == [url("porn"), url("gambling")]


def test_update_mismatch_writes_nothing(tmp_path: Path, pins: dict[str, str]) -> None:
    fetch = FakeFetch({url("porn"): PORN + b"0.0.0.0 evil.example\n"})
    with pytest.raises(ImportFailed, match="sha256"):
        update(("porn",), tmp_path, fetch)
    assert list(tmp_path.iterdir()) == []


def test_load_imported_reads_cache(tmp_path: Path, pins: dict[str, str]) -> None:
    update(("porn", "gambling"), tmp_path, fetch_ok())
    names, skipped = load_imported(("porn", "gambling"), tmp_path)
    assert "bet.example" in names and "good.example" in names
    assert skipped == 2


@pytest.mark.parametrize("tamper", [False, True])
def test_load_imported_missing_or_tampered(
    tmp_path: Path, pins: dict[str, str], tamper: bool
) -> None:
    if tamper:
        (tmp_path / "porn.hosts").write_bytes(PORN + b"0.0.0.0 x.example\n")
    with pytest.raises(ImportFailed, match="import update"):
        load_imported(("porn",), tmp_path)


# --- plan and hosts layer ---

CONFIG = """
schema = 1
[layers]
hosts = true
firefox = ["zen"]
[block]
domains = ["d.com"]
[allow]
domains = ["music.youtube.com"]
[import]
stevenblack = ["porn"]
"""


def test_plan_imported_names_minus_allow_and_curated(tmp_path: Path) -> None:
    (tmp_path / "c.toml").write_text(CONFIG)
    names, _ = parse_hosts(PORN.decode())
    plan = compile_plan(load_config(tmp_path / "c.toml"), names)
    assert plan.imported_names == ("bad.example", "good.example")
    assert "d.com" in plan.hosts_names


def test_imported_names_emit_ipv4_only(tmp_path: Path) -> None:
    (tmp_path / "c.toml").write_text(CONFIG)
    plan = compile_plan(load_config(tmp_path / "c.toml"), {"bad.example"})
    lines = block_lines(plan)
    assert "0.0.0.0 bad.example" in lines and ":: bad.example" not in lines
    assert "0.0.0.0 d.com" in lines and ":: d.com" in lines
    [artifact] = HostsLayer().generate(plan)
    assert artifact.content.decode().splitlines() == lines


def test_max_lines_matches_applier() -> None:
    assert f"readonly MAX_LINES={MAX_LINES}" in APPLIER.read_text()


# --- CLI ---


@dataclass
class Probe:
    def read_hosts(self) -> str:
        return ""

    def hosts_flags(self) -> str:
        return "schg"

    def resolve(self, name: str) -> list[str]:
        return ["0.0.0.0"]

    def managed_prefs(self, bundle_id: str) -> dict[str, Any] | None:
        return None


@pytest.fixture
def cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pins: dict[str, str]) -> Path:
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    config = tmp_path / "config.toml"
    config.write_text(CONFIG)
    return config


def run(config: Path, *argv: str, fetch: FakeFetch | None = None) -> int:
    env = Env(probe=Probe(), opener=lambda _: None, fetcher=fetch or fetch_ok())
    return main([*argv, "--config", str(config)], env)


def test_cli_import_update_then_apply(cli: Path, capsys: pytest.CaptureFixture[str]) -> None:
    build = cli.parent / "build"
    assert run(cli, "import", "update") == 0
    assert "porn" in capsys.readouterr().out
    assert run(cli, "apply", "--build-dir", str(build), "--no-open") == 0
    text = (build / BLOCK_FILE).read_text()
    assert "0.0.0.0 good.example\n" in text and ":: good.example" not in text
    assert "music.youtube.com" not in text


def test_cli_apply_without_cache_exits_2(cli: Path, capsys: pytest.CaptureFixture[str]) -> None:
    build = cli.parent / "build"
    assert run(cli, "apply", "--build-dir", str(build)) == 2
    assert "import update" in capsys.readouterr().err
    assert not build.exists()
    assert run(cli, "verify") == 2
    capsys.readouterr()
    run(cli, "rollback")  # exit code depends on this machine's applier; the cache isn't needed
    assert "import update" not in capsys.readouterr().err


def test_cli_import_update_mismatch_exits_2(cli: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = FakeFetch({url("porn"): b"0.0.0.0 other.example\n"})
    assert run(cli, "import", "update", fetch=bad) == 2
    assert "sha256" in capsys.readouterr().err


def test_cli_apply_over_cap_exits_2(
    cli: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import web_blocker.cli as cli_mod

    monkeypatch.setattr(cli_mod, "MAX_LINES", 3)
    build = cli.parent / "build"
    assert run(cli, "import", "update") == 0
    assert run(cli, "apply", "--build-dir", str(build)) == 2
    assert "3" in capsys.readouterr().err
    assert not build.exists()
