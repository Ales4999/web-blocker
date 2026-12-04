"""Layer adapter interface (ADR-0001 D2): pure `generate`, read-only `verify`."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

from web_blocker.plan import BlockPlan
from web_blocker.probe import Probe


@dataclass(frozen=True)
class Artifact:
    relpath: str  # under the build dir
    content: bytes
    install: Literal["root-applier", "profile-approval"]


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str = ""


class Layer(Protocol):
    name: str

    def generate(self, plan: BlockPlan) -> list[Artifact]: ...

    def verify(self, plan: BlockPlan, probe: Probe) -> list[Check]: ...
