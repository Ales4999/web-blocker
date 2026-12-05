"""Specs 0008, 0009: README, hardening guide, learn track and LICENSE stay true to the code."""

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
LEARN_DIR = ROOT / "docs" / "learn"
LEARN = (
    LEARN_DIR / "README.md",
    LEARN_DIR / "website-blocking.md",
    LEARN_DIR / "configuration-profiles.md",
)
DOCS = (README, HARDENING, *LEARN)


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


@pytest.mark.parametrize("path", DOCS, ids=lambda p: str(p.relative_to(ROOT)))
def test_toml_examples_are_valid_configs(path: Path) -> None:
    blocks = re.findall(r"```toml\n(.*?)```", _text(path), re.DOTALL)
    if path == README:
        assert blocks, "README must show an example config"
    for block in blocks:
        compile_plan(config.parse_config(tomllib.loads(block)))


@pytest.mark.parametrize("path", DOCS, ids=lambda p: str(p.relative_to(ROOT)))
def test_named_commands_exist(path: Path) -> None:
    parser = build_parser()
    for command in re.findall(r"`(web-blocker(?: [^`]*)?)`", _text(path)):
        try:
            parser.parse_args(shlex.split(command)[1:])
        except SystemExit as exc:  # --version / --help exit 0; bad commands exit 2
            assert exc.code == 0, f"{path.name}: `{command}` is not a valid command"


@pytest.mark.parametrize("path", DOCS, ids=lambda p: str(p.relative_to(ROOT)))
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


def test_learn_pages_exist_and_are_linked() -> None:
    for page in LEARN:
        assert page.exists(), f"missing {page.relative_to(ROOT)}"
    assert "docs/learn/README.md" in _text(README)


# Obsidian syntax and the origin setup's personal paths/identifiers must not leak into the repo.
FORBIDDEN = [
    r"\[\[",  # wikilink
    r"^> \[!",  # callout
    r"\A---\n",  # frontmatter
    r"/Users/",
    r"\.local/share/web-block\b",
    r"\blocal\.web-block\b(?!er)",
    r"\bapply-block\.sh\b",
    r"\bzen-policy\.json\b",
]


@pytest.mark.parametrize("path", LEARN, ids=lambda p: p.name)
def test_learn_pages_have_no_vault_syntax_or_personal_paths(path: Path) -> None:
    text = _text(path)
    for pattern in FORBIDDEN:
        assert not re.search(pattern, text, re.MULTILINE), f"{path.name}: matches {pattern}"


@pytest.mark.parametrize("path", LEARN[1:], ids=lambda p: p.name)
def test_learn_steps_pair_concept_with_example(path: Path) -> None:
    lines = _text(path).splitlines()
    concepts = [i for i, line in enumerate(lines) if line.startswith("- **Concept:**")]
    assert concepts, f"{path.name}: no Concept lines"
    for i in concepts:
        following = lines[i + 1 :]
        nxt = next(j for j, line in enumerate(following) if line.startswith("- **"))
        assert following[nxt].startswith("- **Example:**"), f"{path.name}:{i + 1}: no Example"
