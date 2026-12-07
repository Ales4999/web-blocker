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
CONFIG_REF = ROOT / "docs" / "config.md"
LEARN_DIR = ROOT / "docs" / "learn"
STEP_PAGES = (
    LEARN_DIR / "website-blocking.md",
    LEARN_DIR / "configuration-profiles.md",
)
LEARN = (LEARN_DIR / "README.md", LEARN_DIR / "concepts.md", *STEP_PAGES)
DOCS = (README, HARDENING, CONFIG_REF, *LEARN)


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
    assert "docs/config.md" in _text(README)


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


@pytest.mark.parametrize("path", STEP_PAGES, ids=lambda p: p.name)
def test_learn_steps_pair_concept_with_example(path: Path) -> None:
    lines = _text(path).splitlines()
    concepts = [i for i, line in enumerate(lines) if line.startswith("- **Concept:**")]
    assert concepts, f"{path.name}: no Concept lines"
    for i in concepts:
        following = lines[i + 1 :]
        nxt = next(j for j, line in enumerate(following) if line.startswith("- **"))
        assert following[nxt].startswith("- **Example:**"), f"{path.name}:{i + 1}: no Example"


# Spec 0017: docs never show a real-looking private address (loopback 127.0.0.1 is fine).
PRIVATE_IPV4 = re.compile(
    r"\b(?:10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])|192\.168|169\.254"
    r"|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7]))\.\d{1,3}\.\d{1,3}\b"
)


@pytest.mark.parametrize("path", DOCS, ids=lambda p: str(p.relative_to(ROOT)))
def test_docs_have_no_private_addresses(path: Path) -> None:
    assert not PRIVATE_IPV4.search(_text(path)), f"{path.name}: private address"


def test_private_address_pattern() -> None:
    for sample in ("10.0.0.1", "172.16.4.2", "192.168.1.20", "169.254.0.9", "100.64.0.1"):
        assert PRIVATE_IPV4.search(f"host {sample} nas"), sample
    for sample in ("127.0.0.1", "0.0.0.0", "192.0.2.1", "93.184.215.14", "172.32.0.1"):
        assert not PRIVATE_IPV4.search(f"host {sample} nas"), sample
