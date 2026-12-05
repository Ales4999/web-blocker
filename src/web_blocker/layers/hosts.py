"""/etc/hosts layer: generates the data file the root applier installs (ADR-0001 D3)."""

from __future__ import annotations

from importlib import resources
from pathlib import Path

from web_blocker.layers import Artifact, Check
from web_blocker.plan import BlockPlan
from web_blocker.probe import Probe

MARKER_START = "# >>> web-blocker"
MARKER_END = "# <<< web-blocker"
APPLIER = Path(str(resources.files("web_blocker").joinpath("libexec", "web-blocker-apply")))
BLOCK_FILE = "hosts-block.txt"
SAMPLE_SIZE = 3
MAX_LINES = 200_000  # mirrors MAX_LINES in libexec/web-blocker-apply


def block_lines(plan: BlockPlan) -> list[str]:
    curated = [line for name in plan.hosts_names for line in (f"0.0.0.0 {name}", f":: {name}")]
    return curated + [f"0.0.0.0 {name}" for name in plan.imported_names]


def installed_block(hosts_text: str) -> list[str] | None:
    """Lines between the markers, or None unless there is exactly one well-formed block."""
    lines = hosts_text.splitlines()
    if lines.count(MARKER_START) != 1 or lines.count(MARKER_END) != 1:
        return None
    start, end = lines.index(MARKER_START), lines.index(MARKER_END)
    return lines[start + 1 : end] if start < end else None


class HostsLayer:
    name = "hosts"

    def generate(self, plan: BlockPlan) -> list[Artifact]:
        if not plan.hosts:
            return []
        content = "".join(f"{line}\n" for line in block_lines(plan)).encode("ascii")
        return [Artifact(BLOCK_FILE, content, "root-applier")]

    def verify(self, plan: BlockPlan, probe: Probe) -> list[Check]:
        if not plan.hosts:
            return []
        block = installed_block(probe.read_hosts())
        checks = [Check("hosts block present", block is not None, "" if block else "no block")]

        if block is None:
            checks.append(Check("hosts block matches plan", False, "no block to compare"))
        else:
            want, have = set(block_lines(plan)), set(block)
            missing, extra = sorted(want - have), sorted(have - want)
            detail = "; ".join(
                part
                for part in (
                    f"missing {len(missing)}: {', '.join(missing[:5])}" if missing else "",
                    f"extra {len(extra)}: {', '.join(extra[:5])}" if extra else "",
                )
                if part
            )
            checks.append(Check("hosts block matches plan", not missing and not extra, detail))

        flags = probe.hosts_flags()
        checks.append(Check("hosts locked", "schg" in flags.split(","), f"flags: {flags}"))

        for name in plan.hosts_names[:SAMPLE_SIZE]:
            answers = probe.resolve(name)
            blocked = ("0.0.0.0", "::")  # noqa: S104 - compared, never bound
            ok = bool(answers) and all(a in blocked for a in answers)
            checks.append(
                Check(f"resolves to 0.0.0.0: {name}", ok, ", ".join(answers) or "no answer")
            )
        return checks
