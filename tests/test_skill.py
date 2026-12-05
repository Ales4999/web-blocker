"""Spec 0007: the agent skill and its guide stay true to the CLI and the config schema."""

import re
import shlex
import tomllib
from pathlib import Path

import pytest

from web_blocker import config
from web_blocker.cli import build_parser
from web_blocker.plan import compile_plan

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "web-blocker" / "SKILL.md"
GUIDE = ROOT / "docs" / "agents.md"
DOCS = (SKILL, GUIDE)


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _front_matter(text: str) -> dict[str, str]:
    match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    assert match, "SKILL.md must start with YAML front matter"
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        assert sep, f"front matter line is not 'key: value': {line!r}"
        fields[key.strip()] = value.strip()
    return fields


def test_skill_front_matter() -> None:
    fields = _front_matter(_text(SKILL))
    assert fields.get("name") == "web-blocker"
    description = fields.get("description", "")
    assert description
    assert len(description) <= 1024


@pytest.mark.parametrize("path", DOCS, ids=lambda p: p.name)
def test_toml_examples_are_valid_configs(path: Path) -> None:
    blocks = re.findall(r"```toml\n(.*?)```", _text(path), re.DOTALL)
    if path == SKILL:
        assert blocks, "SKILL.md must show an example config"
    for block in blocks:
        compile_plan(config.parse_config(tomllib.loads(block)))


@pytest.mark.parametrize("path", DOCS, ids=lambda p: p.name)
def test_named_commands_exist(path: Path) -> None:
    commands = re.findall(r"`(web-blocker(?: [^`]*)?)`", _text(path))
    assert commands, f"{path.name} names no web-blocker command"
    parser = build_parser()
    for command in commands:
        argv = shlex.split(command)[1:]
        try:
            parser.parse_args(argv)
        except SystemExit as exc:  # --version / --help exit 0; bad commands exit 2
            assert exc.code == 0, f"{path.name}: `{command}` is not a valid command"


@pytest.mark.parametrize(
    "name",
    [
        *config.PRESETS,
        *config.FIREFOX_BROWSERS,
        *config.CHROMIUM_BROWSERS,
        *config.DNS_PRESETS,
        *config.IMPORT_CATEGORIES,
    ],
)
def test_skill_names_every_choice(name: str) -> None:
    assert f"`{name}`" in _text(SKILL), f"SKILL.md doesn't list `{name}`"


def test_skill_states_never_sudo() -> None:
    assert "Never run `sudo`" in _text(SKILL)
