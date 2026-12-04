"""Command-line entry point. The CLI never escalates privileges (ADR-0001 D3)."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from web_blocker import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="web-blocker",
        description="Layered website blocking for macOS from one TOML config.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    build_parser().parse_args(argv)
    return 0
