"""Spec 0008: README, hardening guide and LICENSE stay true to the code."""

import re
import shlex
import tomllib
from pathlib import Path

import pytest

from web_blocker import config
from web_blocker.cli import build_parser
from web_blocker.plan import compile_plan

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
HARDENING = ROOT / "docs" / "hardening.md"
DOCS = (README, HARDENING)


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


@pytest.mark.parametrize("path", DOCS, ids=lambda p: p.name)
def test_toml_examples_are_valid_configs(path: Path) -> None:
    blocks = re.findall(r"```toml\n(.*?)```", _text(path), re.DOTALL)
    if path == README:
        assert blocks, "README must show an example config"
    for block in blocks:
        compile_plan(config.parse_config(tomllib.loads(block)))


@pytest.mark.parametrize("path", DOCS, ids=lambda p: p.name)
def test_named_commands_exist(path: Path) -> None:
    parser = build_parser()
    for command in re.findall(r"`(web-blocker(?: [^`]*)?)`", _text(path)):
        try:
            parser.parse_args(shlex.split(command)[1:])
        except SystemExit as exc:  # --version / --help exit 0; bad commands exit 2
            assert exc.code == 0, f"{path.name}: `{command}` is not a valid command"


@pytest.mark.parametrize("path", DOCS, ids=lambda p: p.name)
def test_relative_links_resolve(path: Path) -> None:
    for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", _text(path)):
        if re.match(r"^[a-z]+:", target):
            continue
        assert (path.parent / target).exists(), f"{path.name}: broken link {target}"


@pytest.mark.parametrize(
    "heading",
    ["Install", "Quick start", "What each layer stops", "Rollback", "Hardening", "License"],
)
def test_readme_sections(heading: str) -> None:
    assert re.search(rf"^## {re.escape(heading)}", _text(README), re.MULTILINE)


def test_license_is_mit_without_names() -> None:
    text = _text(ROOT / "LICENSE")
    assert text.startswith("MIT License")
    assert "Copyright (c) 2026 The web-blocker contributors" in text
