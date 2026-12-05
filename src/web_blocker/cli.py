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

from web_blocker import __version__, imports
from web_blocker.config import DEFAULT_CONFIG_PATH, Config, ConfigError, load_config
from web_blocker.layers import Artifact, Layer
from web_blocker.layers.browsers import PROFILE_FILE, BrowsersLayer
from web_blocker.layers.hosts import APPLIER, BLOCK_FILE, MAX_LINES, HostsLayer, block_lines
from web_blocker.plan import BlockPlan, compile_plan
from web_blocker.probe import MacProbe, Probe

INSTALLED_APPLIER = Path("/usr/local/sbin/web-blocker-apply")
KNOWN_ARTIFACTS = (BLOCK_FILE, PROFILE_FILE)
LAYERS: tuple[Layer, ...] = (HostsLayer(), BrowsersLayer())
DEVICE_MANAGEMENT = "System Settings > General > Device Management"

EXIT_OK, EXIT_CHECK_FAILED, EXIT_USAGE = 0, 1, 2


def _open(path: Path) -> None:
    subprocess.run(["/usr/bin/open", str(path)], check=False)  # noqa: S603 - fixed binary


def unsafe_install_dir(target: Path, root_uid: int = 0) -> Path | None:
    """First existing folder above target not owned by root or writable by group/others.

    Whoever can write such a folder can swap the applier before the next sudo (spec 0012).
    Missing folders are skipped: `install -d` creates them root-owned.
    """
    for folder in target.parents:
        try:
            st = folder.stat()
        except FileNotFoundError:
            continue
        if st.st_uid != root_uid or st.st_mode & 0o022:
            return folder
    return None


@dataclass
class Env:
    """System access used by the CLI; tests replace every field."""

    probe: Probe = field(default_factory=MacProbe)
    opener: Callable[[Path], None] = _open
    installed_applier: Path = INSTALLED_APPLIER
    fetcher: imports.Fetcher = imports.fetch_https
    unsafe_dir: Callable[[Path], Path | None] = unsafe_install_dir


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
    imp = sub.add_parser("import", help="manage imported block lists")
    imp_sub = imp.add_subparsers(dest="import_command", required=True)
    imp_sub.add_parser(
        "update", parents=[common], help="download and verify the pinned StevenBlack lists"
    )
    return parser


def _config(path: Path) -> Config | None:
    try:
        return load_config(path)
    except FileNotFoundError:
        print(f"config not found: {path.expanduser()}", file=sys.stderr)
    except ConfigError as exc:
        for error in exc.errors:
            print(f"config error: {error}", file=sys.stderr)
    return None


def _load(path: Path, with_imports: bool = True) -> BlockPlan | None:
    """Config → plan; imported names come only from the verified cache (spec 0006)."""
    cfg = _config(path)
    if cfg is None:
        return None
    imported: set[str] = set()
    try:
        if with_imports and cfg.hosts and cfg.imports:
            imported, _ = imports.load_imported(cfg.imports, imports.default_cache_dir())
        return compile_plan(cfg, imported)
    except imports.ImportFailed as exc:
        print(f"import error: {exc}", file=sys.stderr)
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
    lines = len(block_lines(plan)) if plan.hosts else 0
    if lines > MAX_LINES:
        print(
            f"hosts block has {lines} lines; the applier accepts at most {MAX_LINES}. "
            "Drop an [import] category.",
            file=sys.stderr,
        )
        return EXIT_USAGE
    artifacts = [a for layer in LAYERS for a in layer.generate(plan)]
    _write(build, artifacts)
    print(f"Wrote {len(artifacts)} artifact(s) to {build}")
    steps: list[str] = []
    refused: Path | None = None
    applier = shlex.quote(str(INSTALLED_APPLIER))  # printed path; env's is only read
    for artifact in artifacts:
        path = build / artifact.relpath
        if artifact.install == "root-applier":
            unsafe = env.unsafe_dir(INSTALLED_APPLIER)
            if unsafe is not None:
                refused = unsafe
                continue
            if not _applier_current(env.installed_applier):
                folder = shlex.quote(str(INSTALLED_APPLIER.parent))
                steps.append(
                    "Install or update the root applier (once per release):\n"
                    f"  sudo install -d -o root -g wheel -m 755 {folder}\n"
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
    if refused is not None:
        print(
            f"web-blocker: not printing the hosts sudo lines: {refused} is not owned by root or is"
            " writable by group or others, so a program running as you could replace the root"
            f" applier in {INSTALLED_APPLIER.parent}. See docs/hardening.md.",
            file=sys.stderr,
        )
        return EXIT_USAGE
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


def cmd_import_update(cfg: Config, env: Env) -> int:
    if not cfg.imports:
        print("No [import] stevenblack categories configured; nothing to update.")
        return EXIT_OK
    cache = imports.default_cache_dir()
    try:
        report = imports.update(cfg.imports, cache, env.fetcher)
    except imports.ImportFailed as exc:
        print(f"import error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    for line in report:
        print(line)
    print(f"Cached in {cache}. Next: web-blocker apply")
    return EXIT_OK


def main(argv: Sequence[str] | None = None, env: Env | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return EXIT_OK
    env = env or Env()
    if args.command == "import":
        cfg = _config(args.config)
        return EXIT_USAGE if cfg is None else cmd_import_update(cfg, env)
    plan = _load(args.config, with_imports=args.command != "rollback")
    if plan is None:
        return EXIT_USAGE
    if args.command == "apply":
        return cmd_apply(plan, args.build_dir or default_build_dir(), args.no_open, env)
    if args.command == "verify":
        return cmd_verify(plan, env)
    return cmd_rollback(plan)
