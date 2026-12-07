"""Command-line entry point. The CLI never escalates privileges (ADR-0001 D3).

`apply` writes artifacts and prints the human's privileged steps; `verify` is read-only;
`rollback` only prints. System access goes through `Env` so tests can fake it.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shlex
import stat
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
# Absolute paths in printed lines, so a shell alias or PATH entry cannot stand in (spec 0018).
SUDO = "/usr/bin/sudo"
INSTALL = "/usr/bin/install"
KNOWN_ARTIFACTS = (BLOCK_FILE, PROFILE_FILE)
LAYERS: tuple[Layer, ...] = (HostsLayer(), BrowsersLayer())
# Where macOS lists profiles: 15+ first, then older paths (spec 0019).
DEVICE_MANAGEMENT = (
    "System Settings > General > Device Management"
    " (macOS 13–14: System Settings > Privacy & Security > Profiles;"
    " macOS 11–12: System Preferences > Profiles)"
)

EXIT_OK, EXIT_CHECK_FAILED, EXIT_USAGE = 0, 1, 2


def _open(path: Path) -> None:
    subprocess.run(["/usr/bin/open", str(path)], check=False)  # noqa: S603 - fixed binary


def ls_acl_allows(listing: str) -> bool:
    """True if `ls -lde` output lists an ACL entry that grants something (spec 0018)."""
    return any(" allow " in f" {line} " for line in listing.splitlines()[1:])


def acl_allows(path: Path) -> bool:
    """Whether path carries an "allow" ACL entry; fails closed when it cannot tell."""
    if sys.platform != "darwin":
        return False  # macOS ACLs only; Linux CI has none to check
    try:
        out = subprocess.run(  # noqa: S603 - fixed binary, path after --
            ["/bin/ls", "-lde", "--", str(path)], capture_output=True, text=True, check=True
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return True
    return ls_acl_allows(out)


def _unsafe_entry(st: os.stat_result, root_uid: int) -> bool:
    return st.st_uid != root_uid or bool(st.st_mode & 0o022)


def unsafe_install_dir(
    target: Path, root_uid: int = 0, acl_allows: Callable[[Path], bool] = acl_allows
) -> Path | None:
    """First existing folder above target that a non-root program could change.

    That is a symlink, a folder not owned by root, one writable by group/others, or one
    with an "allow" ACL: whoever can change it can swap the applier before the next sudo
    (specs 0012, 0018). Missing folders are skipped: `install -d` creates them root-owned.
    """
    for folder in target.parents:
        try:
            st = folder.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(st.st_mode) or _unsafe_entry(st, root_uid) or acl_allows(folder):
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
    root_uid: int = 0
    acl_allows: Callable[[Path], bool] = acl_allows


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
            print(f"config error: {_shown(error)}", file=sys.stderr)
    return None


def _shown(text: str) -> str:
    """Escape control characters so config text can't forge printed lines (spec 0020)."""
    return "".join(c if c.isprintable() else repr(c)[1:-1] for c in text)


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
        print(f"import error: {_shown(str(exc))}", file=sys.stderr)
    except ConfigError as exc:
        for error in exc.errors:
            print(f"config error: {_shown(error)}", file=sys.stderr)
    return None


def _write(build: Path, artifacts: list[Artifact]) -> None:
    build.mkdir(parents=True, exist_ok=True, mode=0o700)
    generated = {a.relpath for a in artifacts}
    for name in KNOWN_ARTIFACTS:
        if name not in generated:
            (build / name).unlink(missing_ok=True)
    for artifact in artifacts:
        tmp = build / f".{artifact.relpath}.tmp"
        tmp.write_bytes(artifact.content)
        tmp.replace(build / artifact.relpath)


def _applier_current(installed: Path, env: Env) -> bool:
    """Installed as `install` leaves it: one root-owned regular file, same bytes (spec 0018)."""
    try:
        st = installed.lstat()
        if (
            not stat.S_ISREG(st.st_mode)
            or _unsafe_entry(st, env.root_uid)
            or st.st_nlink != 1
            or env.acl_allows(installed)
        ):
            return False
        return installed.read_bytes() == APPLIER.read_bytes()
    except OSError:
        return False


def _root_path_problem(env: Env, need_applier: bool) -> str | None:
    """Why the printed root lines can't be trusted, or None (specs 0012, 0018, 0020).

    need_applier: the line runs the installed applier as it is (rollback), so it must be a
    root-owned file only root can change; its bytes may be an older release.
    """
    unsafe = env.unsafe_dir(INSTALLED_APPLIER)
    if unsafe is not None:
        return (
            f"{unsafe} is not owned by root, is writable by group or others, is a symlink,"
            " or has an ACL that grants access, so a program running as you could replace"
            f" the root applier in {INSTALLED_APPLIER.parent}"
        )
    installed = env.installed_applier
    try:
        st = installed.lstat()
    except FileNotFoundError:
        return f"{installed} is missing, so there is nothing to run" if need_applier else None
    except OSError:
        return f"could not check {installed}"
    if not stat.S_ISREG(st.st_mode):
        return (
            f"{installed} exists but is not a regular file (a symlink or a folder?);"
            " check what it is and remove it as an admin before installing"
        )
    if need_applier and (
        _unsafe_entry(st, env.root_uid) or st.st_nlink != 1 or env.acl_allows(installed)
    ):
        return f"{installed} is not a root-owned file that only root can change"
    return None


def _refuse(problem: str) -> None:
    print(
        f"web-blocker: not printing the hosts sudo lines: {problem}. See docs/hardening.md.",
        file=sys.stderr,
    )


def cmd_apply(plan: BlockPlan, build: Path, no_open: bool, env: Env) -> int:
    lines = len(block_lines(plan)) if plan.hosts else 0
    if lines > MAX_LINES:
        print(
            f"hosts block has {lines} lines; the applier accepts at most {MAX_LINES}. "
            "Drop an [import] category.",
            file=sys.stderr,
        )
        return EXIT_USAGE
    if not str(build).isprintable():
        print(
            "web-blocker: the build path has non-printable characters; pick another",
            file=sys.stderr,
        )
        return EXIT_USAGE
    artifacts = [a for layer in LAYERS for a in layer.generate(plan)]
    _write(build, artifacts)
    print(f"Wrote {len(artifacts)} artifact(s) to {build}")
    steps: list[str] = []
    refused: str | None = None
    install_first = False
    applier = shlex.quote(str(INSTALLED_APPLIER))  # printed path; env's is only read
    for artifact in artifacts:
        path = build / artifact.relpath
        if artifact.install == "root-applier":
            refused = _root_path_problem(env, need_applier=False)
            if refused is not None:
                continue
            if not _applier_current(env.installed_applier, env):
                # install copies the source's ACL to the root copy (spec 0020).
                if env.acl_allows(APPLIER):
                    refused = (
                        f"{APPLIER} has an ACL entry that grants access, and install would"
                        f" copy it to {INSTALLED_APPLIER}; remove it (chmod -N {APPLIER})"
                    )
                    continue
                folder = shlex.quote(str(INSTALLED_APPLIER.parent))
                steps.append(
                    "Install or update the root applier (once per release):\n"
                    f"  {SUDO} {INSTALL} -d -o root -g wheel -m 755 {folder}\n"
                    f"  {SUDO} {INSTALL} -o root -g wheel -m 755"
                    f" {shlex.quote(str(APPLIER))} {applier}\n"
                    "  Then run web-blocker apply again: it checks the installed copy"
                    " before it prints the line that runs it."
                )
                install_first = True  # no apply line until a rerun sees the new copy
                continue
            digest = hashlib.sha256(artifact.content).hexdigest()
            steps.append(
                "Apply the hosts block:\n"
                f"  {SUDO} {applier} apply {shlex.quote(str(path))} {digest}"
            )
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
        _refuse(refused)
        return EXIT_USAGE
    if install_first:
        return EXIT_OK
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


def cmd_rollback(plan: BlockPlan, env: Env) -> int:
    problem = _root_path_problem(env, need_applier=True)
    steps = (
        []
        if problem
        else [f"Remove the hosts block:\n  {SUDO} {shlex.quote(str(INSTALLED_APPLIER))} remove"]
    )
    steps.append(
        f'Remove the profile "{plan.display_name}: browser policies" in {DEVICE_MANAGEMENT}'
    )
    print("To undo the block (you run these):")
    for n, step in enumerate(steps, 1):
        print(f"{n}. {step}")
    if problem:
        _refuse(problem)
        return EXIT_USAGE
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
    return cmd_rollback(plan, env)
