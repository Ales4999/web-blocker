import uuid

from web_blocker.identifiers import WEB_BLOCKER_NS, payload_uuid


def test_namespace_is_pinned() -> None:
    # Changing this orphans every installed profile (ADR-0001 D4).
    assert WEB_BLOCKER_NS == uuid.UUID("c8186ca9-61cf-4e58-a7b3-abbe9949f9ec")


def test_payload_uuid_is_deterministic_uuid5() -> None:
    first = payload_uuid("local.web-blocker.browsers")
    assert first == payload_uuid("local.web-blocker.browsers")
    assert uuid.UUID(first).version == 5
    assert first == first.upper()


def test_payload_uuid_differs_per_identifier() -> None:
    assert payload_uuid("local.web-blocker.browsers") != payload_uuid(
        "local.web-blocker.browsers.com.google.Chrome"
    )
