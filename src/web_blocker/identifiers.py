"""Stable profile identifiers (ADR-0001 D4).

PayloadUUIDs are uuid5 of a fixed namespace and the payload identifier, so regenerating a
profile gives byte-identical output and a reinstall replaces the same profile.
WEB_BLOCKER_NS was generated once and must never change: changing it orphans installed profiles.
"""

from __future__ import annotations

import uuid

WEB_BLOCKER_NS = uuid.UUID("c8186ca9-61cf-4e58-a7b3-abbe9949f9ec")


def payload_uuid(payload_identifier: str) -> str:
    """Return the PayloadUUID for a payload identifier, upper-case as Apple tools emit it."""
    return str(uuid.uuid5(WEB_BLOCKER_NS, payload_identifier)).upper()
