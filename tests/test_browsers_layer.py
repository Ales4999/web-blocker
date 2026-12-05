import plistlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from web_blocker.config import parse_config
from web_blocker.identifiers import payload_uuid
from web_blocker.layers import Check
from web_blocker.layers.browsers import (
    CHROMIUM_FAMILY,
    FIREFOX_FAMILY,
    PROFILE_FILE,
    BrowsersLayer,
)
from web_blocker.plan import PRESET_NAMES, BlockPlan, compile_plan

GOLDEN = Path(__file__).parent / "golden" / "web-blocker-browsers.mobileconfig"
CF_FAMILY = "https://family.cloudflare-dns.com/dns-query"


def plan_of(
    domains: tuple[str, ...] = (),
    urls: tuple[str, ...] = (),
    allow: tuple[str, ...] = (),
    firefox: tuple[str, ...] = ("zen",),
    dns: str = "cloudflare-family",
    presets: tuple[str, ...] = (),
    chromium: tuple[str, ...] = (),
) -> BlockPlan:
    return compile_plan(
        parse_config(
            {
                "schema": 1,
                "dns": {"provider": dns},
                "layers": {"firefox": list(firefox), "chromium": list(chromium)},
                "block": {"domains": list(domains), "urls": list(urls), "presets": list(presets)},
                "allow": {"domains": list(allow)},
            }
        )
    )


def profile_of(plan: BlockPlan) -> dict[str, Any]:
    [artifact] = BrowsersLayer().generate(plan)
    assert artifact.relpath == PROFILE_FILE == "web-blocker-browsers.mobileconfig"
    assert artifact.install == "profile-approval"
    data: dict[str, Any] = plistlib.loads(artifact.content)
    return data


def prefs_of(plan: BlockPlan, bundle_id: str = "app.zen-browser.zen") -> dict[str, Any]:
    payload = next(
        p for p in profile_of(plan)["PayloadContent"] if bundle_id in p["PayloadContent"]
    )
    prefs: dict[str, Any] = payload["PayloadContent"][bundle_id]["Forced"][0][
        "mcx_preference_settings"
    ]
    return prefs


# --- semantics table (spec 0003) ---


def test_domain_blocks_apex_and_subdomains() -> None:
    assert prefs_of(plan_of(domains=("d.com",)))["WebsiteFilter"]["Block"] == [
        "*://*.d.com/*",
        "*://d.com/*",
    ]


def test_url_with_path_blocks_path_prefix_on_host_and_subdomains() -> None:
    assert prefs_of(plan_of(urls=("d.com/p/q",)))["WebsiteFilter"]["Block"] == [
        "*://*.d.com/p/q*",
        "*://d.com/p/q*",
    ]


def test_url_without_path_blocks_host_and_subdomains() -> None:
    assert prefs_of(plan_of(urls=("h.d.com",)))["WebsiteFilter"]["Block"] == [
        "*://*.h.d.com/*",
        "*://h.d.com/*",
    ]


def test_allow_becomes_exceptions() -> None:
    wf = prefs_of(plan_of(domains=("d.com",), allow=("x.d.com",)))["WebsiteFilter"]
    assert wf["Exceptions"] == ["*://*.x.d.com/*", "*://x.d.com/*"]


def test_block_is_sorted_and_deduped() -> None:
    block = prefs_of(plan_of(domains=("b.com", "a.com"), urls=("a.com",)))["WebsiteFilter"]["Block"]
    assert block == sorted(set(block))
    assert block == ["*://*.a.com/*", "*://*.b.com/*", "*://a.com/*", "*://b.com/*"]


def test_no_artifact_without_browsers() -> None:
    assert BrowsersLayer().generate(plan_of(domains=("d.com",), firefox=())) == []


# --- policy keys and DoH ---


def test_enterprise_policies_enabled() -> None:
    assert prefs_of(plan_of(domains=("d.com",)))["EnterprisePoliciesEnabled"] is True


@pytest.mark.parametrize(
    ("provider", "url"),
    [
        ("cloudflare-family", CF_FAMILY),
        ("https://dns.example/dns-query", "https://dns.example/dns-query"),
    ],
)
def test_doh_locked_to_provider(provider: str, url: str) -> None:
    assert prefs_of(plan_of(domains=("d.com",), dns=provider))["DNSOverHTTPS"] == {
        "Enabled": True,
        "ProviderURL": url,
        "Locked": True,
        "Fallback": False,
    }


def test_doh_none_emits_no_doh_key() -> None:
    assert "DNSOverHTTPS" not in prefs_of(plan_of(domains=("d.com",), dns="none"))


# --- identifiers (D4) and profile shape ---


def test_profile_identifiers_and_uuids() -> None:
    profile = profile_of(plan_of(domains=("d.com",), firefox=("zen", "firefox", "librewolf")))
    assert profile["PayloadType"] == "Configuration"
    assert profile["PayloadScope"] == "System"
    assert profile["PayloadRemovalDisallowed"] is True  # removal asks for an admin password
    assert profile["PayloadIdentifier"] == "local.web-blocker.browsers"
    assert profile["PayloadUUID"] == payload_uuid("local.web-blocker.browsers")
    payloads = profile["PayloadContent"]
    bundles = [next(iter(p["PayloadContent"])) for p in payloads]
    assert bundles == sorted(FIREFOX_FAMILY.values())
    for p, bundle in zip(payloads, bundles, strict=True):
        assert p["PayloadType"] == "com.apple.ManagedClient.preferences"
        assert p["PayloadIdentifier"] == f"local.web-blocker.browsers.{bundle}"
        assert p["PayloadUUID"] == payload_uuid(p["PayloadIdentifier"])


def test_only_enabled_browsers_get_payloads() -> None:
    profile = profile_of(plan_of(domains=("d.com",), firefox=("firefox",)))
    assert [next(iter(p["PayloadContent"])) for p in profile["PayloadContent"]] == [
        "org.mozilla.firefox"
    ]


def test_generate_matches_golden_for_all_presets() -> None:
    plan = plan_of(
        presets=PRESET_NAMES,
        allow=ORIGIN_ALLOW,
        firefox=tuple(FIREFOX_FAMILY),
        chromium=tuple(CHROMIUM_FAMILY),
    )
    [artifact] = BrowsersLayer().generate(plan)
    bundles = [
        next(iter(p["PayloadContent"])) for p in plistlib.loads(artifact.content)["PayloadContent"]
    ]
    assert bundles == sorted([*FIREFOX_FAMILY.values(), *CHROMIUM_FAMILY.values()])
    assert artifact.content == GOLDEN.read_bytes()
    assert b"/Users/" not in artifact.content


# --- origin parity: rev-3 Zen policy (copied block list, no personal identifiers) ---

ORIGIN_ALLOW = ("music.youtube.com", "player.vimeo.com")
ORIGIN_REV3_BLOCK = {
    *(f"*://{d}/*" for d in ("youtu.be", "tv.apple.com")),
    *(
        p
        for d in (
            "youtube.com reddit.com redd.it x.com twitter.com tiktok.com instagram.com vimeo.com "
            "netflix.com hbomax.com max.com disneyplus.com primevideo.com hulu.com "
            "crunchyroll.com peacocktv.com paramountplus.com twitch.tv kick.com tubitv.com "
            "pluto.tv fubo.tv sling.com dailymotion.com 123movies.net 123moviesfree.net "
            "fmovies.to soap2day.to hianime.to"
        ).split()
        for p in (f"*://{d}/*", f"*://*.{d}/*")
    ),
    "*://*.youtube-nocookie.com/*",
    "*://*.youtubekids.com/*",
}


def test_rev3_presets_cover_origin_zen_block() -> None:
    wf = prefs_of(plan_of(presets=PRESET_NAMES, allow=ORIGIN_ALLOW))["WebsiteFilter"]
    block = set(wf["Block"])
    assert ORIGIN_REV3_BLOCK <= block
    assert {"*://music.youtube.com/*", "*://player.vimeo.com/*"} <= set(wf["Exceptions"])
    # origin's '*://*.amazon.com/gp/video/*' is covered by the broader prefix rule
    assert "*://*.amazon.com/gp/video*" in block


# --- verify (L1) with a fake probe ---


@dataclass
class FakeProbe:
    prefs: dict[str, dict[str, Any]] = field(default_factory=dict)

    def read_hosts(self) -> str:
        return ""

    def hosts_flags(self) -> str:
        return ""

    def resolve(self, name: str) -> list[str]:
        return []

    def managed_prefs(self, bundle_id: str) -> dict[str, Any] | None:
        return self.prefs.get(bundle_id)


def by_name(checks: list[Check]) -> dict[str, Check]:
    return {c.name: c for c in checks}


def test_verify_landed() -> None:
    plan = plan_of(domains=("d.com",), firefox=("zen", "firefox"))
    probe = FakeProbe(
        {
            "app.zen-browser.zen": prefs_of(plan),
            "org.mozilla.firefox": {**prefs_of(plan, "org.mozilla.firefox"), "Other": 1},
        }
    )
    checks = by_name(BrowsersLayer().verify(plan, probe))
    assert checks["policy landed: zen"].ok
    assert checks["policy landed: firefox"].ok  # unrelated keys are ignored


def test_verify_missing_and_drifted() -> None:
    plan = plan_of(domains=("d.com", "e.com"), firefox=("zen", "firefox"))
    drifted = prefs_of(plan)
    drifted["WebsiteFilter"] = {**drifted["WebsiteFilter"], "Block": ["*://d.com/*"]}
    checks = by_name(BrowsersLayer().verify(plan, FakeProbe({"app.zen-browser.zen": drifted})))
    zen, firefox = checks["policy landed: zen"], checks["policy landed: firefox"]
    assert not zen.ok and "WebsiteFilter" in zen.detail
    assert not firefox.ok and "no managed preferences" in firefox.detail


def test_verify_empty_without_browsers() -> None:
    assert BrowsersLayer().verify(plan_of(firefox=()), FakeProbe()) == []


# --- Chromium family (spec 0004) ---

CHROME = "com.google.Chrome"


def chrome_prefs(**kw: Any) -> dict[str, Any]:
    return prefs_of(plan_of(firefox=(), chromium=("chrome",), **kw), CHROME)


def test_chromium_domain_url_and_allow_rules() -> None:
    prefs = chrome_prefs(
        domains=("b.com", "a.com"), urls=("d.com/p/q", "a.com"), allow=("x.d.com",)
    )
    assert prefs["URLBlocklist"] == ["a.com", "b.com", "d.com/p/q"]
    assert prefs["URLAllowlist"] == ["x.d.com"]


def test_chromium_allowlist_present_when_empty() -> None:
    assert chrome_prefs(domains=("d.com",))["URLAllowlist"] == []


@pytest.mark.parametrize(
    ("provider", "url"),
    [
        ("cloudflare-family", CF_FAMILY),
        ("https://dns.example/dns-query", "https://dns.example/dns-query"),
    ],
)
def test_chromium_doh_secure(provider: str, url: str) -> None:
    prefs = chrome_prefs(domains=("d.com",), dns=provider)
    assert prefs["DnsOverHttpsMode"] == "secure"
    assert prefs["DnsOverHttpsTemplates"] == url


def test_chromium_doh_none_emits_no_doh_keys() -> None:
    prefs = chrome_prefs(domains=("d.com",), dns="none")
    assert "DnsOverHttpsMode" not in prefs and "DnsOverHttpsTemplates" not in prefs


def test_chromium_only_profile_and_identifiers() -> None:
    plan = plan_of(domains=("d.com",), firefox=(), chromium=("chrome",))
    [payload] = profile_of(plan)["PayloadContent"]
    assert list(payload["PayloadContent"]) == [CHROME]
    assert payload["PayloadIdentifier"] == f"local.web-blocker.browsers.{CHROME}"
    assert payload["PayloadUUID"] == payload_uuid(payload["PayloadIdentifier"])


def test_no_artifact_without_any_browser() -> None:
    assert BrowsersLayer().generate(plan_of(domains=("d.com",), firefox=(), chromium=())) == []


def test_rev3_presets_cover_origin_domains_in_chromium() -> None:
    blocklist = set(chrome_prefs(presets=PRESET_NAMES, allow=ORIGIN_ALLOW)["URLBlocklist"])
    origin_hosts = {
        p.removeprefix("*://").removeprefix("*.").split("/")[0] for p in ORIGIN_REV3_BLOCK
    }
    assert origin_hosts <= blocklist
    assert "amazon.com/gp/video" in blocklist


def test_verify_chromium_landed_missing_drifted() -> None:
    plan = plan_of(domains=("d.com",), firefox=(), chromium=("chrome", "brave", "edge"))
    good = prefs_of(plan, CHROME)
    drifted = {**good, "DnsOverHttpsMode": "automatic"}
    probe = FakeProbe({CHROME: good, CHROMIUM_FAMILY["brave"]: drifted})
    checks = by_name(BrowsersLayer().verify(plan, probe))
    assert checks["policy landed: chrome"].ok
    assert not checks["policy landed: brave"].ok
    assert "DnsOverHttpsMode" in checks["policy landed: brave"].detail
    assert "no managed preferences" in checks["policy landed: edge"].detail
