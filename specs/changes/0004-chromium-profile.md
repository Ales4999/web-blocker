# 0004 chromium-profile
**Why:** Chromium-family browsers (Chrome, Brave, Edge, Arc) bypass `/etc/hosts` once DoH or cached DNS is in play and need their own URL policies. Spike S-1 proved that Chrome honors `URLBlocklist` and `DnsOverHttpsMode=secure` from a hand-installed profile. This slice adds the Chromium family to the browser profile from 0003, so the user still approves only one profile.

**What:**
- `layers/browsers.py`: `CHROMIUM_FAMILY = {"arc": "company.thebrowser.Browser", "brave": "com.brave.Browser", "chrome": "com.google.Chrome", "edge": "com.microsoft.Edge"}`. One `com.apple.ManagedClient.preferences` payload per enabled Chromium browser in the same `web-blocker-browsers.mobileconfig`, sorted by bundle id with the Firefox payloads.
- Policy keys (ADR-0001 D2): `URLBlocklist`, `URLAllowlist`, `DnsOverHttpsMode = "secure"`, `DnsOverHttpsTemplates = <provider URL>`. `dns.provider = "none"` → no DoH keys.
- `verify` (L1) covers Chromium payloads the same way as Firefox: managed prefs hold the generated keys.

**Semantics (as tests):** Chromium URL filters match a host and its subdomains, with an optional path prefix.
| Plan input | Chromium policy |
|---|---|
| `block_domains` has `d.com` | `URLBlocklist` has `d.com` |
| `block_urls` has `d.com/p/q` | `URLBlocklist` has `d.com/p/q` |
| `allow_domains` has `x.d.com` | `URLAllowlist` has `x.d.com` |
| lists | sorted, deduped; `URLAllowlist` present even when empty |
| `chromium = []`, `firefox = []` | no artifact |
| `chromium = ["chrome"]` only | profile with the Chrome payload only |

**Out of scope:** CLI wiring (S4). L2 behavioral probe (headless Chrome, S4 or later). README support matrix (S6): Chrome verified (S-1); Brave and Edge "expected to work"; Arc "untested, may ignore policies".

**Acceptance criteria:**
- [x] Every row of the semantics table is a test
- [x] DoH: cloudflare-family, custom URL and `none` each tested for Chromium
- [x] Identifiers follow D4 (`<identifier>.browsers.<bundle_id>`, uuid5)
- [x] Golden `.mobileconfig` covers all presets and all seven browsers; byte-identical on regenerate; `plutil -lint` OK
- [x] The rev-3 presets compile to a `URLBlocklist` that covers every domain in the origin's rev-3 Zen block list
- [x] `verify` reports landed / missing / drifted for a Chromium browser with a fake probe
- [x] Gate green

**Status:** implemented on `feat/0004-chromium-profile` (stacked on `feat/0003-firefox-profile`; rebase onto main after #5 merges)
