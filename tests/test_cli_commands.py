import hashlib
import os
import shlex
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from web_blocker.cli import INSTALLED_APPLIER, Env, ls_acl_allows, main, unsafe_install_dir
from web_blocker.config import load_config
from web_blocker.layers.browsers import PROFILE_FILE, BrowsersLayer
from web_blocker.layers.hosts import APPLIER, BLOCK_FILE, HostsLayer
from web_blocker.plan import compile_plan

CONFIG = """
schema = 1
[layers]
hosts = true
firefox = ["zen"]
chromium = ["chrome"]
[block]
domains = ["d.com"]
"""


@dataclass
class FakeProbe:
    hosts_text: str = ""
    prefs: dict[str, dict[str, Any]] = field(default_factory=dict)

    def read_hosts(self) -> str:
        return self.hosts_text

    def hosts_flags(self) -> str:
        return "schg"

    def resolve(self, name: str) -> list[str]:
        return ["0.0.0.0"]

    def managed_prefs(self, bundle_id: str) -> dict[str, Any] | None:
        return self.prefs.get(bundle_id)


@dataclass
class Harness:
    tmp: Path
    opened: list[Path] = field(default_factory=list)
    probe: FakeProbe = field(default_factory=FakeProbe)

    @property
    def config(self) -> Path:
        return self.tmp / "config.toml"

    @property
    def build(self) -> Path:
        return self.tmp / "build"

    unsafe: Path | None = None
    root_uid: int = field(default_factory=os.getuid)
    acl: set[Path] = field(default_factory=set)

    def env(self, installed: Path | None = None) -> Env:
        return Env(
            probe=self.probe,
            opener=self.opened.append,
            installed_applier=installed or self.tmp / "missing-applier",
            unsafe_dir=lambda _path: self.unsafe,
            root_uid=self.root_uid,
            acl_allows=lambda path: path in self.acl,
        )

    def run(self, *argv: str, installed: Path | None = None) -> int:
        return main([*argv, "--config", str(self.config)], self.env(installed))


@pytest.fixture
def h(tmp_path: Path) -> Harness:
    harness = Harness(tmp_path)
    harness.config.write_text(CONFIG)
    return harness


def plan_for(h: Harness) -> Any:
    return compile_plan(load_config(h.config))


# --- apply ---


def test_apply_writes_generated_artifacts(h: Harness) -> None:
    assert h.run("apply", "--build-dir", str(h.build)) == 0
    plan = plan_for(h)
    [hosts] = HostsLayer().generate(plan)
    [profile] = BrowsersLayer().generate(plan)
    assert (h.build / BLOCK_FILE).read_bytes() == hosts.content
    assert (h.build / PROFILE_FILE).read_bytes() == profile.content
    assert sorted(p.name for p in h.build.iterdir()) == sorted([BLOCK_FILE, PROFILE_FILE])


def test_apply_removes_stale_artifacts_of_disabled_layers(h: Harness) -> None:
    h.build.mkdir()
    (h.build / PROFILE_FILE).write_text("stale")
    (h.build / "notes.txt").write_text("user file")
    h.config.write_text(
        CONFIG.replace('firefox = ["zen"]', "firefox = []").replace(
            'chromium = ["chrome"]', "chromium = []"
        )
    )
    assert h.run("apply", "--build-dir", str(h.build), "--no-open") == 0
    assert not (h.build / PROFILE_FILE).exists()
    assert (h.build / "notes.txt").exists()  # only known artifacts are cleaned
    assert (h.build / BLOCK_FILE).exists()


def test_apply_opens_profile_unless_no_open(h: Harness) -> None:
    h.run("apply", "--build-dir", str(h.build))
    assert h.opened == [h.build / PROFILE_FILE]
    h.opened.clear()
    h.run("apply", "--build-dir", str(h.build), "--no-open")
    assert h.opened == []


def test_apply_prints_quoted_sudo_lines(h: Harness, capsys: pytest.CaptureFixture[str]) -> None:
    build = h.tmp / "build dir"
    h.run("apply", "--build-dir", str(build), "--no-open")
    out = capsys.readouterr().out
    block = shlex.quote(str(build / BLOCK_FILE))
    digest = hashlib.sha256((build / BLOCK_FILE).read_bytes()).hexdigest()
    assert f"/usr/bin/sudo {INSTALLED_APPLIER} apply {block} {digest}" not in out  # missing
    assert "Device Management" in out
    assert "/usr/bin/sudo /usr/bin/install -o root -g wheel -m 755" in out
    current = h.tmp / "installed"
    current.write_bytes(APPLIER.read_bytes())
    main(
        ["apply", "--config", str(h.config), "--build-dir", str(build), "--no-open"], h.env(current)
    )
    assert f"/usr/bin/sudo {INSTALLED_APPLIER} apply {block} {digest}" in capsys.readouterr().out


def test_apply_skips_install_line_when_applier_current(
    h: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    current = h.tmp / "installed"
    current.write_bytes(APPLIER.read_bytes())
    h.run("apply", "--build-dir", str(h.build), "--no-open", installed=current)
    assert "/usr/bin/install" not in capsys.readouterr().out


def test_apply_shows_install_line_when_applier_differs(
    h: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    old = h.tmp / "installed"
    old.write_text("#!/bin/sh\n# old\n")
    h.run("apply", "--build-dir", str(h.build), "--no-open", installed=old)
    assert "/usr/bin/sudo /usr/bin/install -o root -g wheel -m 755" in capsys.readouterr().out


def test_install_step_creates_the_folder_first(
    h: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    h.run("apply", "--build-dir", str(h.build), "--no-open")
    out = capsys.readouterr().out
    mkdir = f"/usr/bin/sudo /usr/bin/install -d -o root -g wheel -m 755 {INSTALLED_APPLIER.parent}"
    assert mkdir in out
    assert out.index(mkdir) < out.index("/usr/bin/install -o root")


def test_apply_refuses_sudo_lines_when_install_dir_unsafe(
    h: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    h.unsafe = Path("/usr/local")
    current = h.tmp / "installed"
    current.write_bytes(APPLIER.read_bytes())
    assert h.run("apply", "--build-dir", str(h.build), "--no-open", installed=current) == 2
    captured = capsys.readouterr()
    assert str(INSTALLED_APPLIER) + " apply" not in captured.out
    assert "/usr/bin/install" not in captured.out
    assert "/usr/local" in captured.err and "root" in captured.err
    assert (h.build / BLOCK_FILE).exists()  # files are still built


def test_unsafe_install_dir_finds_writable_folder(tmp_path: Path) -> None:
    shared = tmp_path / "shared"
    (shared / "sbin").mkdir(parents=True)
    shared.chmod(0o777)
    assert unsafe_install_dir(shared / "sbin" / "tool", root_uid=tmp_path.stat().st_uid) == shared


def test_unsafe_install_dir_flags_non_root_owner(tmp_path: Path) -> None:
    target = tmp_path / "missing" / "tool"  # missing folders are skipped
    assert unsafe_install_dir(target, root_uid=tmp_path.stat().st_uid + 1) == tmp_path


def test_unsafe_install_dir_accepts_root_owned_chain() -> None:
    assert unsafe_install_dir(Path("/usr/bin/env")) is None


# --- spec 0018: install path, installed applier, printed paths ---


def _installed_copy(h: Harness) -> Path:
    path = h.tmp / "installed"
    path.write_bytes(APPLIER.read_bytes())
    return path


def _install_lines_for(h: Harness, installed: Path, capsys: pytest.CaptureFixture[str]) -> bool:
    h.run("apply", "--build-dir", str(h.build), "--no-open", installed=installed)
    return "/usr/bin/install -o root" in capsys.readouterr().out


def test_symlinked_applier_is_refused(h: Harness, capsys: pytest.CaptureFixture[str]) -> None:
    link = h.tmp / "link"
    link.symlink_to(_installed_copy(h))  # spec 0020: refused, no longer reinstalled over
    assert not _install_lines_for(h, link, capsys)


def test_hard_linked_applier_is_reinstalled(h: Harness, capsys: pytest.CaptureFixture[str]) -> None:
    real = _installed_copy(h)
    os.link(real, h.tmp / "other-name")
    assert _install_lines_for(h, real, capsys)


def test_applier_not_owned_by_root_is_reinstalled(
    h: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    h.root_uid = os.getuid() + 1
    assert _install_lines_for(h, _installed_copy(h), capsys)


def test_writable_applier_is_reinstalled(h: Harness, capsys: pytest.CaptureFixture[str]) -> None:
    real = _installed_copy(h)
    real.chmod(0o775)
    assert _install_lines_for(h, real, capsys)


def test_applier_with_allow_acl_is_reinstalled(
    h: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    real = _installed_copy(h)
    h.acl.add(real)
    assert _install_lines_for(h, real, capsys)


def test_unsafe_install_dir_flags_symlinked_folder(tmp_path: Path) -> None:
    (tmp_path / "real").mkdir()
    (tmp_path / "link").symlink_to(tmp_path / "real")
    uid = tmp_path.stat().st_uid
    found = unsafe_install_dir(tmp_path / "link" / "tool", root_uid=uid, acl_allows=lambda _: False)
    assert found == tmp_path / "link"


def test_unsafe_install_dir_flags_allow_acl(tmp_path: Path) -> None:
    folder = tmp_path / "sbin"
    folder.mkdir()
    uid = tmp_path.stat().st_uid
    found = unsafe_install_dir(folder / "tool", root_uid=uid, acl_allows=lambda p: p == folder)
    assert found == folder


def test_ls_acl_parser() -> None:
    head = "drwxr-xr-x+ 3 root  wheel  96 Dec  5 15:38 /usr/local/sbin\n"
    assert not ls_acl_allows("drwxr-xr-x  3 root  wheel  96 Dec  5 15:38 /usr/local/sbin\n")
    assert not ls_acl_allows(head + " 0: group:everyone deny delete\n")
    assert ls_acl_allows(head + " 0: user:someone allow add_file,delete_child\n")


def test_apply_refuses_non_printable_build_path(
    h: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    build = h.tmp / "build\x1b[2K"
    assert h.run("apply", "--build-dir", str(build), "--no-open") == 2
    captured = capsys.readouterr()
    assert "sudo" not in captured.out
    assert "non-printable" in captured.err


def test_apply_creates_private_build_dir(h: Harness) -> None:
    h.run("apply", "--build-dir", str(h.build), "--no-open")
    assert h.build.stat().st_mode & 0o077 == 0


def test_default_build_dir_honors_xdg_state_home(
    h: Harness, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(h.tmp / "state"))
    assert h.run("apply", "--no-open") == 0
    assert (h.tmp / "state" / "web-blocker" / "build" / BLOCK_FILE).exists()


# --- config errors ---


def test_invalid_config_exits_2_with_all_errors(
    h: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    h.config.write_text('schema = 1\n[block]\ndomains = ["bad_name", "-a.com"]\n')
    assert h.run("apply", "--build-dir", str(h.build)) == 2
    err = capsys.readouterr().err
    assert "bad_name" in err and "-a.com" in err
    assert not h.build.exists()


def test_missing_config_exits_2(h: Harness, capsys: pytest.CaptureFixture[str]) -> None:
    h.config.unlink()
    assert h.run("verify") == 2
    assert "config.toml" in capsys.readouterr().err


# --- verify ---


def test_verify_exit_1_when_a_check_fails(h: Harness, capsys: pytest.CaptureFixture[str]) -> None:
    assert h.run("verify") == 1
    out = capsys.readouterr().out
    assert "FAIL" in out and "hosts block present" in out and "policy landed: zen" in out


def test_verify_exit_0_when_everything_landed(h: Harness) -> None:
    from web_blocker.layers.browsers import CHROMIUM_FAMILY, FIREFOX_FAMILY, _payloads
    from web_blocker.layers.hosts import MARKER_END, MARKER_START, block_lines

    plan = plan_for(h)
    h.probe.hosts_text = "\n".join([MARKER_START, *block_lines(plan), MARKER_END]) + "\n"
    h.probe.prefs = {bundle: prefs for bundle, (_, prefs) in _payloads(plan).items()}
    assert set(h.probe.prefs) == {FIREFOX_FAMILY["zen"], CHROMIUM_FAMILY["chrome"]}
    assert h.run("verify") == 0


# --- rollback ---


def test_rollback_prints_steps_and_writes_nothing(
    h: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    installed = _installed_copy(h)
    before = sorted(h.tmp.rglob("*"))
    assert h.run("rollback", installed=installed) == 0
    out = capsys.readouterr().out
    assert f"/usr/bin/sudo {INSTALLED_APPLIER} remove" in out
    assert "web-blocker: browser policies" in out
    assert sorted(h.tmp.rglob("*")) == before
    assert h.opened == []


# --- spec 0020: rollback and reinstall paths, printed names ---


def test_rollback_refuses_root_line_when_install_dir_unsafe(
    h: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    h.unsafe = Path("/usr/local")
    assert h.run("rollback", installed=_installed_copy(h)) == 2
    captured = capsys.readouterr()
    assert "remove" not in captured.out
    assert "browser policies" in captured.out  # the profile step is still shown
    assert "/usr/local" in captured.err


@pytest.mark.parametrize("kind", ["missing", "writable", "symlink"])
def test_rollback_refuses_untrusted_applier(
    h: Harness, capsys: pytest.CaptureFixture[str], kind: str
) -> None:
    installed = h.tmp / "missing-applier"
    if kind == "writable":
        installed = _installed_copy(h)
        installed.chmod(0o777)
    elif kind == "symlink":
        installed = h.tmp / "link"
        installed.symlink_to(_installed_copy(h))
    assert h.run("rollback", installed=installed) == 2
    captured = capsys.readouterr()
    assert "remove" not in captured.out
    assert str(installed) in captured.err


def test_rollback_accepts_older_trusted_applier(h: Harness) -> None:
    old = h.tmp / "old"
    old.write_text("#!/bin/sh\n# older release\n")
    assert h.run("rollback", installed=old) == 0  # an older applier can still remove


def test_apply_refuses_when_installed_path_is_not_a_file(
    h: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    target = h.tmp / "dir"
    target.mkdir()
    link = h.tmp / "link"
    link.symlink_to(target)  # `install` would copy into the folder, leaving the link
    assert h.run("apply", "--build-dir", str(h.build), "--no-open", installed=link) == 2
    captured = capsys.readouterr()
    assert "/usr/bin/install" not in captured.out
    assert " apply " not in captured.out
    assert str(link) in captured.err


# --- spec 0020, Codex round 3 ---


def test_install_run_prints_no_apply_line(h: Harness, capsys: pytest.CaptureFixture[str]) -> None:
    assert h.run("apply", "--build-dir", str(h.build), "--no-open") == 0
    out = capsys.readouterr().out
    assert "/usr/bin/install -o root" in out
    assert f"{INSTALLED_APPLIER} apply" not in out
    assert "web-blocker apply again" in out
    assert "web-blocker verify" not in out


def test_apply_refuses_package_applier_with_allow_acl(
    h: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    h.acl = {APPLIER}
    assert h.run("apply", "--build-dir", str(h.build), "--no-open") == 2
    captured = capsys.readouterr()
    assert "/usr/bin/install" not in captured.out
    assert "ACL" in captured.err and str(APPLIER) in captured.err


def test_package_applier_acl_ignored_when_installed_copy_current(h: Harness) -> None:
    h.acl = {APPLIER}
    current = h.tmp / "installed"
    current.write_bytes(APPLIER.read_bytes())
    assert h.run("apply", "--build-dir", str(h.build), "--no-open", installed=current) == 0


def test_config_errors_escape_control_characters(
    h: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    h.config.write_text(CONFIG + '\n"x\\nsudo rm -rf /" = 1\n')
    assert h.run("apply", "--build-dir", str(h.build), "--no-open") == 2
    err = capsys.readouterr().err
    assert not any(line.startswith("sudo") for line in err.splitlines())
    assert "\\nsudo" in err


@pytest.mark.parametrize("command", ["apply", "rollback"])
def test_profile_step_names_every_macos_path(
    h: Harness, capsys: pytest.CaptureFixture[str], command: str
) -> None:
    args = ("apply", "--build-dir", str(h.build), "--no-open") if command == "apply" else (command,)
    h.run(*args)
    out = capsys.readouterr().out
    assert "System Settings > General > Device Management" in out  # macOS 15+
    assert "System Settings > Privacy & Security > Profiles" in out  # macOS 13-14 (spec 0019)
    assert "System Preferences > Profiles" in out  # macOS 11-12
