# 0003 firefox-profile
**Why:** The browser layer enforces the block inside browsers that bypass `/etc/hosts` (DoH, cached DNS) and adds path rules and exceptions that hosts can't express. Firefox-family browsers (Zen, Firefox, LibreWolf) read enterprise policies from managed preferences, which a configuration profile installs. This slice builds that profile from the `BlockPlan`; S3 adds Chromium payloads to the same profile.

**What:**
- `layers/browsers.py`: `BrowsersLayer` (name `browsers`) builds one `web-blocker-browsers.mobileconfig` (ADR-0001 D2: one browser profile, one approval). Install mode `profile-approval`. No artifact when no browser is enabled.
- Firefox family as data: `FIREFOX_FAMILY = {"zen": "app.zen-browser.zen", "firefox": "org.mozilla.firefox", "librewolf": "io.gitlab.librewolf-community"}`. One `com.apple.ManagedClient.preferences` payload per enabled browser, sorted by bundle id, `Forced` → `mcx_preference_settings`.
- Policy keys (D2): `EnterprisePoliciesEnabled`, `WebsiteFilter{Block, Exceptions}`, `DNSOverHTTPS{Enabled, ProviderURL, Locked, Fallback=false}`. `dns.provider = "cloudflare-family"` → `https://family.cloudflare-dns.com/dns-query`; an `https://` URL is used as given; `"none"` → no `DNSOverHTTPS` key.
- Identifiers (D4): top level `<identifier>.browsers`, payload `<identifier>.browsers.<bundle_id>`, `PayloadUUID = payload_uuid(identifier)`. `PayloadScope = System`. Serialized with `plistlib` (XML, sorted keys) so output is byte-stable.
- `probe.py`: `Probe.managed_prefs(bundle_id) -> dict | None`, reading `/Library/Managed Preferences/<bundle_id>.plist` (world-readable, no root). `MacProbe` implements it.
- `BrowsersLayer.verify` (L1, *landed*): per enabled Firefox-family browser, the managed prefs hold the generated policy keys with equal values.

**Semantics (as tests):**
| Plan input | Firefox `WebsiteFilter` / policy |
|---|---|
| `block_domains` has `d.com` | `Block` has `*://d.com/*`, `*://*.d.com/*` |
| `block_urls` has `d.com/p/q` | `Block` has `*://d.com/p/q*`, `*://*.d.com/p/q*` |
| `block_urls` has `h.d.com` (no path) | `Block` has `*://h.d.com/*`, `*://*.h.d.com/*` |
| `allow_domains` has `x.d.com` | `Exceptions` has `*://x.d.com/*`, `*://*.x.d.com/*` |
| `Block`/`Exceptions` order | sorted, deduped |
| `firefox = []` (and no chromium yet) | no artifact |

**Resolved ambiguities:**
- D2 lists layer names `firefox`/`chromium`, but also mandates a single browser profile. One `BrowsersLayer` owns the profile; families stay data tables (D2 "families are data, not classes"). S3 adds `CHROMIUM_FAMILY` rows and keys to the same layer.
- L1 checks managed prefs, not installed profile ids: without root, `profiles list` shows only user profiles, while `/Library/Managed Preferences/*.plist` is world-readable (checked 2026-12-04).
- URL and allow rules cover the host and its subdomains, like `domains`. This is a superset of the origin's rev-3 Zen policy, which had `tv.apple.com` exact and `*.amazon.com/gp/video/*` subdomains only.

**Out of scope:** Chromium payloads (S3). CLI `apply`/`verify` wiring (S4). L2 behavioral check (manual for Firefox in v1). Installing the profile (human, step 5).

**Acceptance criteria:**
- [x] Every row of the semantics table is a test
- [x] DoH: cloudflare-family, custom URL and `none` each tested
- [x] Identifiers and UUIDs follow D4; no personal identifiers in output or golden file
- [x] `generate` is deterministic: all presets + zen, firefox, librewolf match a committed golden `.mobileconfig`
- [x] The rev-3 presets' Zen `Block` is a superset of the origin rev-3 Zen `Block` semantics; every extra pattern is listed in the PR
- [ ] Golden file passes `plutil -lint` (macOS CI job; passes locally)
- [x] `verify` reports landed / missing / drifted per browser with a fake probe
- [x] Gate green

**Status:** implemented on `feat/0003-firefox-profile`; CI plutil pending first push
