"""Command-line entry point. The CLI never escalates privileges (ADR-0001 D3).

`apply` writes artifacts and prints the human's privileged steps; `verify` is read-only;
`rollback` only prints. System access goes through `Env` so tests can fake it.
"""

from __future__ import annotations

import argparse
import os
import shlex
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from web_blocker import __version__
from web_blocker.config import DEFAULT_CONFIG_PATH, ConfigError, load_config
from web_blocker.layers import Artifact, Layer
from web_blocker.layers.browsers import PROFILE_FILE, BrowsersLayer
from web_blocker.layers.hosts import APPLIER, BLOCK_FILE, HostsLayer
from web_blocker.plan import BlockPlan, compile_plan
from web_blocker.probe import MacProbe, Probe

INSTALLED_APPLIER = Path("/usr/local/sbin/web-blocker-apply")
KNOWN_ARTIFACTS = (BLOCK_FILE, PROFILE_FILE)
LAYERS: tuple[Layer, ...] = (HostsLayer(), BrowsersLayer())
DEVICE_MANAGEMENT = "System Settings > General > Device Management"

EXIT_OK, EXIT_CHECK_FAILED, EXIT_USAGE = 0, 1, 2


def _open(path: Path) -> None:
    subprocess.run(["/usr/bin/open", str(path)], check=False)  # noqa: S603 - fixed binary


@dataclass
class Env:
    """System access used by the CLI; tests replace every field."""

    probe: Probe = field(default_factory=MacProbe)
    opener: Callable[[Path], None] = _open
    installed_applier: Path = INSTALLED_APPLIER


def default_build_dir() -> Path:
    state = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(state) / "web-blocker" / "build"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="web-blocker",
        description="Layered website blocking for macOS from one TOML config.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--config", type=Path, default=DEFAULT_CONFIG_PATH, help="config file (%(default)s)"
    )
    sub = parser.add_subparsers(dest="command")
    apply = sub.add_parser(
        "apply", parents=[common], help="generate artifacts and print the human steps"
    )
    apply.add_argument("--build-dir", type=Path, help="output dir (default: XDG state dir)")
    apply.add_argument("--no-open", action="store_true", help="don't open the profile")
    sub.add_parser("verify", parents=[common], help="check that every layer landed")
    sub.add_parser("rollback", parents=[common], help="print the steps to remove the block")
    return parser


def _load(path: Path) -> BlockPlan | None:
    try:
        return compile_plan(load_config(path))
    except FileNotFoundError:
        print(f"config not found: {path.expanduser()}", file=sys.stderr)
    except ConfigError as exc:
        for error in exc.errors:
            print(f"config error: {error}", file=sys.stderr)
    return None


def _write(build: Path, artifacts: list[Artifact]) -> None:
    build.mkdir(parents=True, exist_ok=True)
    generated = {a.relpath for a in artifacts}
    for name in KNOWN_ARTIFACTS:
        if name not in generated:
            (build / name).unlink(missing_ok=True)
    for artifact in artifacts:
        tmp = build / f".{artifact.relpath}.tmp"
        tmp.write_bytes(artifact.content)
        tmp.replace(build / artifact.relpath)


def _applier_current(installed: Path) -> bool:
    try:
        return installed.read_bytes() == APPLIER.read_bytes()
    except OSError:
        return False


def cmd_apply(plan: BlockPlan, build: Path, no_open: bool, env: Env) -> int:
    artifacts = [a for layer in LAYERS for a in layer.generate(plan)]
    _write(build, artifacts)
    print(f"Wrote {len(artifacts)} artifact(s) to {build}")
    steps: list[str] = []
    applier = shlex.quote(str(INSTALLED_APPLIER))  # printed path; env's is only read
    for artifact in artifacts:
        path = build / artifact.relpath
        if artifact.install == "root-applier":
            if not _applier_current(env.installed_applier):
                steps.append(
                    "Install or update the root applier (once per release):\n"
                    f"  sudo install -o root -g wheel -m 755 {shlex.quote(str(APPLIER))} {applier}"
                )
            steps.append(f"Apply the hosts block:\n  sudo {applier} apply {shlex.quote(str(path))}")
        else:
            if not no_open:
                env.opener(path)
            steps.append(
                f"Approve the profile {path.name} in {DEVICE_MANAGEMENT}"
                + ("" if no_open else " (opened for you)")
            )
    if steps:
        print("\nNext steps (you run these; web-blocker never uses sudo):")
        for n, step in enumerate(steps, 1):
            print(f"{n}. {step}")
    print("\nThen run: web-blocker verify")
    return EXIT_OK


def cmd_verify(plan: BlockPlan, env: Env) -> int:
    checks = [c for layer in LAYERS for c in layer.verify(plan, env.probe)]
    for check in checks:
        status = "ok  " if check.ok else "FAIL"
        print(f"{status} {check.name}" + (f": {check.detail}" if check.detail else ""))
    failed = sum(not c.ok for c in checks)
    print(f"\n{len(checks) - failed}/{len(checks)} checks passed")
    return EXIT_CHECK_FAILED if failed else EXIT_OK


def cmd_rollback(plan: BlockPlan) -> int:
    print("To remove the block (you run these):")
    print(f"1. Remove the hosts block:\n  sudo {shlex.quote(str(INSTALLED_APPLIER))} remove")
    print(f'2. Remove the profile "{plan.display_name}: browser policies" in {DEVICE_MANAGEMENT}')
    return EXIT_OK


def main(argv: Sequence[str] | None = None, env: Env | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return EXIT_OK
    env = env or Env()
    plan = _load(args.config)
    if plan is None:
        return EXIT_USAGE
    if args.command == "apply":
        return cmd_apply(plan, args.build_dir or default_build_dir(), args.no_open, env)
    if args.command == "verify":
        return cmd_verify(plan, env)
    return cmd_rollback(plan)
