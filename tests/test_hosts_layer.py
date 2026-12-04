from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from web_blocker.config import parse_config
from web_blocker.layers import Check
from web_blocker.layers.hosts import MARKER_END, MARKER_START, HostsLayer
from web_blocker.plan import PRESET_NAMES, BlockPlan, compile_plan

GOLDEN = Path(__file__).parent / "golden" / "hosts-block.txt"


def plan_of(domains: list[str], hosts: bool = True, presets: tuple[str, ...] = ()) -> BlockPlan:
    return compile_plan(
        parse_config(
            {
                "schema": 1,
                "layers": {"hosts": hosts},
                "block": {"domains": domains, "presets": list(presets)},
            }
        )
    )


def test_generate_emits_ipv4_and_ipv6_lines_sorted_without_markers() -> None:
    [artifact] = HostsLayer().generate(plan_of(["b.com", "a.com"]))
    assert artifact.relpath == "hosts-block.txt"
    assert artifact.install == "root-applier"
    assert artifact.content.decode() == (
        "0.0.0.0 a.com\n:: a.com\n"
        "0.0.0.0 b.com\n:: b.com\n"
        "0.0.0.0 www.a.com\n:: www.a.com\n"
        "0.0.0.0 www.b.com\n:: www.b.com\n"
    )


def test_generate_is_empty_when_layer_disabled() -> None:
    assert HostsLayer().generate(plan_of(["a.com"], hosts=False)) == []


def test_generate_matches_golden_for_all_presets() -> None:
    [artifact] = HostsLayer().generate(plan_of([], presets=PRESET_NAMES))
    assert artifact.content == GOLDEN.read_bytes()


# --- verify (L1) with a fake probe ---


@dataclass
class FakeProbe:
    hosts_text: str = ""
    flags: str = "schg"
    answers: dict[str, list[str]] = field(default_factory=dict)

    def read_hosts(self) -> str:
        return self.hosts_text

    def hosts_flags(self) -> str:
        return self.flags

    def resolve(self, name: str) -> list[str]:
        return self.answers.get(name, ["93.184.216.34"])

    def managed_prefs(self, bundle_id: str) -> dict[str, Any] | None:
        return None


def installed(plan: BlockPlan, extra: str = "") -> str:
    [artifact] = HostsLayer().generate(plan)
    return (
        "127.0.0.1 localhost\n"
        f"{MARKER_START}\n{artifact.content.decode()}{extra}{MARKER_END}\n"
        "::1 localhost\n"
    )


def by_name(checks: list[Check]) -> dict[str, Check]:
    return {c.name: c for c in checks}


def test_verify_passes_when_block_matches_locked_and_resolving() -> None:
    plan = plan_of(["a.com"])
    probe = FakeProbe(
        hosts_text=installed(plan),
        answers={"a.com": ["0.0.0.0"], "www.a.com": ["0.0.0.0", "::"]},
    )
    checks = HostsLayer().verify(plan, probe)
    assert all(c.ok for c in checks), checks
    names = set(by_name(checks))
    assert {"hosts block present", "hosts block matches plan", "hosts locked"} <= names
    assert "resolves to 0.0.0.0: a.com" in names


def test_verify_fails_when_block_missing() -> None:
    checks = by_name(HostsLayer().verify(plan_of(["a.com"]), FakeProbe(hosts_text="")))
    assert not checks["hosts block present"].ok
    assert not checks["hosts block matches plan"].ok


def test_verify_reports_drift_in_block() -> None:
    plan = plan_of(["a.com"])
    probe = FakeProbe(hosts_text=installed(plan, extra="0.0.0.0 stale.com\n"))
    check = by_name(HostsLayer().verify(plan, probe))["hosts block matches plan"]
    assert not check.ok
    assert "stale.com" in check.detail


def test_verify_reports_unlocked_hosts() -> None:
    plan = plan_of(["a.com"])
    probe = FakeProbe(hosts_text=installed(plan), flags="-")
    assert not by_name(HostsLayer().verify(plan, probe))["hosts locked"].ok


def test_verify_reports_name_not_resolving_to_zero() -> None:
    plan = plan_of(["a.com"])
    probe = FakeProbe(hosts_text=installed(plan))
    check = by_name(HostsLayer().verify(plan, probe))["resolves to 0.0.0.0: a.com"]
    assert not check.ok
    assert "93.184.216.34" in check.detail


def test_verify_with_layer_disabled_returns_nothing() -> None:
    assert HostsLayer().verify(plan_of(["a.com"], hosts=False), FakeProbe()) == []
