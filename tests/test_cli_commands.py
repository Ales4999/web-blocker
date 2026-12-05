import shlex
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from web_blocker.cli import INSTALLED_APPLIER, Env, main, unsafe_install_dir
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

    def env(self, installed: Path | None = None) -> Env:
        return Env(
            probe=self.probe,
            opener=self.opened.append,
            installed_applier=installed or self.tmp / "missing-applier",
            unsafe_dir=lambda _path: self.unsafe,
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
    assert f"sudo {INSTALLED_APPLIER} apply {block}" in out
    assert "Device Management" in out
    assert "sudo install -o root -g wheel -m 755" in out  # applier missing


def test_apply_skips_install_line_when_applier_current(
    h: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    current = h.tmp / "installed"
    current.write_bytes(APPLIER.read_bytes())
    h.run("apply", "--build-dir", str(h.build), "--no-open", installed=current)
    assert "sudo install" not in capsys.readouterr().out


def test_apply_shows_install_line_when_applier_differs(
    h: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    old = h.tmp / "installed"
    old.write_text("#!/bin/sh\n# old\n")
    h.run("apply", "--build-dir", str(h.build), "--no-open", installed=old)
    assert "sudo install -o root -g wheel -m 755" in capsys.readouterr().out


def test_install_step_creates_the_folder_first(
    h: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    h.run("apply", "--build-dir", str(h.build), "--no-open")
    out = capsys.readouterr().out
    mkdir = f"sudo install -d -o root -g wheel -m 755 {INSTALLED_APPLIER.parent}"
    assert mkdir in out
    assert out.index(mkdir) < out.index("sudo install -o root")


def test_apply_refuses_sudo_lines_when_install_dir_unsafe(
    h: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    h.unsafe = Path("/usr/local")
    current = h.tmp / "installed"
    current.write_bytes(APPLIER.read_bytes())
    assert h.run("apply", "--build-dir", str(h.build), "--no-open", installed=current) == 2
    captured = capsys.readouterr()
    assert f"sudo {INSTALLED_APPLIER}" not in captured.out
    assert "sudo install" not in captured.out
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
    before = sorted(h.tmp.rglob("*"))
    assert h.run("rollback") == 0
    out = capsys.readouterr().out
    assert f"sudo {INSTALLED_APPLIER} remove" in out
    assert "web-blocker: browser policies" in out
    assert sorted(h.tmp.rglob("*")) == before
    assert h.opened == []
