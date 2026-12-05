from typing import Any

import pytest

from web_blocker.config import ConfigError, parse_config
from web_blocker.plan import PRESET_NAMES, BlockPlan, compile_plan


def plan_of(block: dict[str, Any] | None = None, allow: list[str] | None = None) -> BlockPlan:
    data: dict[str, Any] = {"schema": 1, "block": block or {}}
    if allow is not None:
        data["allow"] = {"domains": allow}
    return compile_plan(parse_config(data))


def compile_errors(block: dict[str, Any]) -> list[str]:
    with pytest.raises(ConfigError) as exc:
        plan_of(block)
    return exc.value.errors


# --- D1 semantics table (specs/changes/0002-hosts-layer.md) ---


def test_domain_gives_apex_and_www_in_hosts_and_domain_for_browsers() -> None:
    plan = plan_of({"domains": ["d.com"]})
    assert plan.hosts_names == ("d.com", "www.d.com")
    assert plan.block_domains == ("d.com",)


def test_hosts_extra_is_hosts_only() -> None:
    plan = plan_of({"hosts_extra": ["m.d.com"]})
    assert plan.hosts_names == ("m.d.com",)
    assert plan.block_domains == ()


def test_url_rule_is_browser_only() -> None:
    plan = plan_of({"urls": ["d.com/path"]})
    assert plan.hosts_names == ()
    assert plan.block_urls == ("d.com/path",)


def test_allow_removes_exact_name_from_hosts_and_is_kept_for_browsers() -> None:
    plan = plan_of({"domains": ["d.com"], "hosts_extra": ["x.d.com"]}, allow=["x.d.com"])
    assert plan.hosts_names == ("d.com", "www.d.com")
    assert plan.allow_domains == ("x.d.com",)


def test_allow_also_removes_subdomains_from_hosts() -> None:
    block = {"domains": ["d.com", "e.com"], "hosts_extra": ["m.d.com", "notd.com"]}
    plan = plan_of(block, allow=["d.com"])
    assert plan.hosts_names == ("e.com", "notd.com", "www.e.com")
    assert plan.block_domains == ("d.com", "e.com")  # browsers: the allow rule wins there


def test_allow_also_removes_imported_subdomains() -> None:
    config = parse_config({"schema": 1, "allow": {"domains": ["d.com"]}})
    plan = compile_plan(config, imported=["ads.d.com", "d.com", "x.com"])
    assert plan.imported_names == ("x.com",)


def test_allow_can_carve_www_out_of_a_domain() -> None:
    plan = plan_of({"domains": ["d.com"]}, allow=["www.d.com"])
    assert plan.hosts_names == ("d.com",)


def test_names_are_lowercased_and_idna_encoded() -> None:
    plan = plan_of({"domains": ["D.COM", "bücher.de"], "urls": ["Bücher.de/Pfad"]})
    assert plan.block_domains == ("d.com", "xn--bcher-kva.de")
    assert plan.block_urls == ("xn--bcher-kva.de/Pfad",)  # paths keep their case


def test_trailing_dot_is_dropped_and_duplicates_merge() -> None:
    plan = plan_of({"domains": ["d.com.", "d.com"], "hosts_extra": ["www.d.com"]})
    assert plan.hosts_names == ("d.com", "www.d.com")
    assert plan.block_domains == ("d.com",)


@pytest.mark.parametrize(
    ("block", "fragment"),
    [
        ({"domains": ["https://d.com"]}, "block.domains"),
        ({"urls": ["https://d.com/x"]}, "block.urls"),
        ({"domains": ["bad_name.com"]}, "bad_name.com"),
        ({"domains": ["-a.com"]}, "-a.com"),
        ({"domains": ["localhost"]}, "localhost"),
        ({"domains": ["1.2.3.4"]}, "1.2.3.4"),
        ({"hosts_extra": ["a" * 64 + ".com"]}, "block.hosts_extra"),
        ({"domains": ["d.com/path"]}, "block.domains"),
        ({"urls": ["d.com/has space"]}, "block.urls"),
        ({"domains": ["a\n.com"]}, "block.domains"),
        ({"hosts_extra": ["m\n.d.com"]}, "block.hosts_extra"),
        ({"urls": ["d\n.com/x"]}, "block.urls"),
    ],
)
def test_invalid_names_are_rejected(block: dict[str, Any], fragment: str) -> None:
    assert any(fragment in e for e in compile_errors(block))


def test_invalid_allow_name_is_rejected() -> None:
    with pytest.raises(ConfigError) as exc:
        plan_of({}, allow=["not a host"])
    assert any("allow.domains" in e for e in exc.value.errors)


def test_plan_carries_profile_dns_and_layers() -> None:
    plan = compile_plan(
        parse_config(
            {
                "schema": 1,
                "dns": {"provider": "cloudflare-family"},
                "layers": {"firefox": ["zen"], "chromium": ["chrome"]},
            }
        )
    )
    assert plan.dns_provider == "cloudflare-family"
    assert plan.firefox == ("zen",)
    assert plan.chromium == ("chrome",)
    assert plan.hosts is True


def test_compile_is_deterministic_regardless_of_input_order() -> None:
    a = plan_of({"domains": ["b.com", "a.com"], "presets": ["piracy", "social"]})
    b = plan_of({"domains": ["a.com", "b.com"], "presets": ["social", "piracy"]})
    assert a == b


# --- Presets: parity with the origin's rev-3 hosts block (ADR-0001 migration delta) ---

ORIGIN_EXACT = (
    "youtube.com www.youtube.com m.youtube.com youtu.be youtube-nocookie.com "
    "www.youtube-nocookie.com youtubekids.com www.youtubekids.com "
    "old.reddit.com new.reddit.com m.reddit.com mobile.x.com mobile.twitter.com m.tiktok.com "
    "play.max.com play.hbomax.com tv.apple.com m.twitch.tv"
).split()
ORIGIN_APEX = (
    "pornhub.com xvideos.com xnxx.com xhamster.com stripchat.com chaturbate.com onlyfans.com "
    "spankbang.com eporner.com youporn.com redtube.com tube8.com txxx.com hqporner.com "
    "porntrex.com beeg.com motherless.com bongacams.com livejasmin.com cam4.com camsoda.com "
    "missav.com missav.ws rule34.xxx nhentai.net e-hentai.org hanime.tv porn.com thumbzilla.com "
    "erome.com "
    "reddit.com redd.it x.com twitter.com tiktok.com instagram.com vimeo.com "
    "netflix.com hbomax.com max.com disneyplus.com primevideo.com hulu.com crunchyroll.com "
    "peacocktv.com paramountplus.com twitch.tv kick.com tubitv.com pluto.tv fubo.tv sling.com "
    "dailymotion.com "
    "123movies.net 123moviesfree.net fmovies.to soap2day.to hianime.to"
).split()
LISTED_SUPERSET = {"www.youtu.be"}


def test_all_presets_reproduce_origin_hosts_plus_listed_superset() -> None:
    origin = set(ORIGIN_EXACT) | {h for d in ORIGIN_APEX for h in (d, f"www.{d}")}
    plan = plan_of({"presets": list(PRESET_NAMES)}, allow=["music.youtube.com", "player.vimeo.com"])
    assert set(plan.hosts_names) - origin == LISTED_SUPERSET
    assert origin - set(plan.hosts_names) == set()


def test_preset_urls_reach_the_plan() -> None:
    plan = plan_of({"presets": ["streaming"]})
    assert "amazon.com/gp/video" in plan.block_urls
    assert "tv.apple.com" in plan.block_urls
