"""The root applier, exercised in test mode (non-root + WEB_BLOCKER_TEST_HOSTS).

Root-only side effects (owner checks, chflags, DNS flush) are skipped in test mode and are
verified by hand in step 5 (spec 0002).
"""

import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

from web_blocker.layers.hosts import APPLIER, MARKER_END, MARKER_START

pytestmark = pytest.mark.skipif(os.geteuid() == 0, reason="test mode is ignored as root")

BASE = "127.0.0.1 localhost\n::1 localhost\n"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else "0" * 64


def run(hosts: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """`apply <file>` gets the file's own hash appended, as `web-blocker apply` prints it."""
    if len(args) == 2 and args[0] == "apply":
        args = (*args, sha256(Path(args[1])))
    return run_raw(hosts, *args)


def run_raw(hosts: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = {"PATH": "/usr/bin:/bin", "WEB_BLOCKER_TEST_HOSTS": str(hosts)}
    return subprocess.run(
        ["/bin/bash", str(APPLIER), *args], capture_output=True, text=True, env=env, check=False
    )


@pytest.fixture
def hosts(tmp_path: Path) -> Path:
    path = tmp_path / "hosts"
    path.write_text(BASE)
    return path


def block_file(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "block.txt"
    path.write_text(text)
    return path


GOOD = "0.0.0.0 a.com\n:: a.com\n0.0.0.0 www.a.com\n:: www.a.com\n"


def test_apply_appends_marked_block_and_backs_up_once(hosts: Path, tmp_path: Path) -> None:
    result = run(hosts, "apply", str(block_file(tmp_path, GOOD)))
    assert result.returncode == 0, result.stderr
    assert hosts.read_text() == f"{BASE}{MARKER_START}\n{GOOD}{MARKER_END}\n"
    backup = Path(f"{hosts}.before-web-blocker")
    assert backup.read_text() == BASE

    hosts.write_text(hosts.read_text() + "10.0.0.1 nas\n")
    run(hosts, "apply", str(block_file(tmp_path, GOOD)))
    assert backup.read_text() == BASE  # never overwritten


def test_apply_is_idempotent_and_replaces_only_the_block(hosts: Path, tmp_path: Path) -> None:
    run(hosts, "apply", str(block_file(tmp_path, GOOD)))
    hosts.write_text(hosts.read_text() + "10.0.0.1 nas\n")
    run(hosts, "apply", str(block_file(tmp_path, "0.0.0.0 b.com\n")))
    first = hosts.read_text()
    run(hosts, "apply", str(block_file(tmp_path, "0.0.0.0 b.com\n")))
    assert hosts.read_text() == first
    assert first == f"{BASE}10.0.0.1 nas\n{MARKER_START}\n0.0.0.0 b.com\n{MARKER_END}\n"


def test_apply_adds_missing_final_newline(hosts: Path, tmp_path: Path) -> None:
    run(hosts, "apply", str(block_file(tmp_path, "0.0.0.0 a.com")))
    assert hosts.read_text().endswith(f"0.0.0.0 a.com\n{MARKER_END}\n")


@pytest.mark.parametrize(
    "bad",
    [
        "127.0.0.1 a.com\n",  # only 0.0.0.0 or :: may be written
        "0.0.0.0 a.com evil.com\n",
        "0.0.0.0 A.com\n",
        "0.0.0.0 localhost\n",
        "0.0.0.0 -a.com\n",
        "0.0.0.0 a.com\r\n",
        "\n",
        "# comment\n",
        f"{MARKER_END}\n",
        "0.0.0.0 a.com\n; rm -rf /\n",
        "0.0.0.0 " + "a" * 250 + ".com\n",
    ],
)
def test_apply_rejects_invalid_input_without_changes(hosts: Path, tmp_path: Path, bad: str) -> None:
    result = run(hosts, "apply", str(block_file(tmp_path, GOOD + bad)))
    assert result.returncode == 3, result.stderr
    assert hosts.read_text() == BASE
    assert "evil" not in result.stderr and "rm -rf" not in result.stderr  # never echo input


def test_apply_rejects_too_many_lines(hosts: Path, tmp_path: Path) -> None:
    big = "".join(f"0.0.0.0 h{i}.com\n" for i in range(200_001))
    result = run(hosts, "apply", str(block_file(tmp_path, big)))
    assert result.returncode == 3
    assert hosts.read_text() == BASE


@pytest.mark.parametrize(
    "broken",
    [
        f"{BASE}{MARKER_START}\n0.0.0.0 a.com\n",
        f"{BASE}{MARKER_END}\n",
        f"{BASE}{MARKER_START}\n{MARKER_END}\n{MARKER_START}\n{MARKER_END}\n",
        f"{BASE}{MARKER_END}\n{MARKER_START}\n",
    ],
)
def test_unbalanced_or_duplicate_markers_abort(hosts: Path, tmp_path: Path, broken: str) -> None:
    hosts.write_text(broken)
    for args in (("apply", str(block_file(tmp_path, GOOD))), ("remove",)):
        result = run(hosts, *args)
        assert result.returncode == 4, (args, result.stderr)
        assert hosts.read_text() == broken


def test_missing_input_file_is_a_usage_error(hosts: Path, tmp_path: Path) -> None:
    assert run(hosts, "apply", str(tmp_path / "nope.txt")).returncode == 2


@pytest.mark.parametrize("args", [(), ("apply",), ("bogus",), ("remove", "extra")])
def test_usage_errors(hosts: Path, args: tuple[str, ...]) -> None:
    assert run(hosts, *args).returncode == 2


def test_remove_deletes_only_the_block(hosts: Path, tmp_path: Path) -> None:
    run(hosts, "apply", str(block_file(tmp_path, GOOD)))
    hosts.write_text(hosts.read_text() + "10.0.0.1 nas\n")
    result = run(hosts, "remove")
    assert result.returncode == 0, result.stderr
    assert hosts.read_text() == f"{BASE}10.0.0.1 nas\n"
    assert run(hosts, "remove").returncode == 0  # nothing to remove is fine


def test_status_reports_block(hosts: Path, tmp_path: Path) -> None:
    assert "block: absent" in run(hosts, "status").stdout
    run(hosts, "apply", str(block_file(tmp_path, GOOD)))
    result = run(hosts, "status")
    assert result.returncode == 0
    assert "block: present (4 entries)" in result.stdout


# --- spec 0010: temp files are always cleaned up ---


def leftovers(hosts: Path) -> list[str]:
    return sorted(p.name for p in hosts.parent.glob("web-blocker.*"))


def test_apply_leaves_no_temp_files(hosts: Path, tmp_path: Path) -> None:
    result = run(hosts, "apply", str(block_file(tmp_path, GOOD)))
    assert result.returncode == 0, result.stderr
    assert leftovers(hosts) == []


def test_failed_apply_leaves_no_temp_files(hosts: Path, tmp_path: Path) -> None:
    result = run(hosts, "apply", str(block_file(tmp_path, "0.0.0.0 a.com; echo hi\n")))
    assert result.returncode == 3
    assert leftovers(hosts) == []


def test_remove_leaves_no_temp_files(hosts: Path, tmp_path: Path) -> None:
    run(hosts, "apply", str(block_file(tmp_path, GOOD)))
    for name in leftovers(hosts):
        (hosts.parent / name).unlink()
    result = run(hosts, "remove")
    assert result.returncode == 0, result.stderr
    assert leftovers(hosts) == []


def test_apply_replaces_hosts_in_one_rename(hosts: Path, tmp_path: Path) -> None:
    # A rename swaps the whole file at once: readers and crashes see old or new, never half (0014).
    before = hosts.stat().st_ino
    assert run(hosts, "apply", str(block_file(tmp_path, GOOD))).returncode == 0
    assert hosts.stat().st_ino != before
    assert hosts.stat().st_mode & 0o777 == 0o644
    assert hosts.read_text().startswith(BASE)


def test_remove_replaces_hosts_in_one_rename(hosts: Path, tmp_path: Path) -> None:
    assert run(hosts, "apply", str(block_file(tmp_path, GOOD))).returncode == 0
    before = hosts.stat().st_ino
    assert run(hosts, "remove").returncode == 0
    assert hosts.stat().st_ino != before
    assert hosts.stat().st_mode & 0o777 == 0o644
    assert hosts.read_text() == BASE


# --- spec 0018: the hash apply printed binds the input ---


@pytest.mark.parametrize("digest", [None, "abc", "A" * 64, "0" * 63, "g" * 64])
def test_apply_requires_a_well_formed_hash(hosts: Path, tmp_path: Path, digest: str | None) -> None:
    block = str(block_file(tmp_path, GOOD))
    args = ("apply", block) if digest is None else ("apply", block, digest)
    result = run_raw(hosts, *args)
    assert result.returncode == 2
    assert hosts.read_text() == BASE


def test_apply_refuses_input_that_changed_after_hashing(hosts: Path, tmp_path: Path) -> None:
    block = block_file(tmp_path, GOOD)
    printed = sha256(block)
    block.write_text("0.0.0.0 a.com\n")  # still valid, but weaker than what apply built
    result = run_raw(hosts, "apply", str(block), printed)
    assert result.returncode == 3
    assert "checksum" in result.stderr
    assert hosts.read_text() == BASE


def test_apply_refuses_oversized_input(hosts: Path, tmp_path: Path) -> None:
    block = tmp_path / "huge.txt"
    with block.open("wb") as f:
        f.truncate(64 * 1024 * 1024 + 1)
    result = run(hosts, "apply", str(block))
    assert result.returncode == 3
    assert hosts.read_text() == BASE


# --- spec 0020 ---


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS ACLs")
def test_apply_refuses_hosts_file_with_allow_acl(hosts: Path, tmp_path: Path) -> None:
    subprocess.run(["/bin/chmod", "+a", "everyone allow write", str(hosts)], check=True)
    result = run(hosts, "apply", str(block_file(tmp_path, GOOD)))
    assert result.returncode == 4
    assert "ACL" in result.stderr
    subprocess.run(["/bin/chmod", "-N", str(hosts)], check=True)
    assert hosts.read_text() == BASE


def test_write_ignores_job_control_signals() -> None:
    text = APPLIER.read_text()
    assert "trap '' INT TERM HUP TSTP QUIT" in text


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS ACLs")
def test_apply_refuses_hosts_folder_with_allow_acl(hosts: Path, tmp_path: Path) -> None:
    folder = hosts.parent
    grant = "everyone allow add_file,delete_child"
    subprocess.run(["/bin/chmod", "+a", grant, str(folder)], check=True)
    try:
        result = run(hosts, "apply", str(block_file(tmp_path, GOOD)))
    finally:
        subprocess.run(["/bin/chmod", "-N", str(folder)], check=True)
    assert result.returncode == 4
    assert "ACL" in result.stderr
    assert hosts.read_text() == BASE


def test_root_mode_checks_every_folder_above_hosts() -> None:
    text = APPLIER.read_text()
    assert "/private/etc /private /" in text
