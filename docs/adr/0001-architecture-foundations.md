# ADR-0001: Architecture foundations — config, layer adapters, root applier, identifiers, name

**Status:** Accepted (2026-12-04, C-06: D1–D5 OK, name web-blocker, DoD migration line amended)
**Date:** 2026-12-04
**Deciders:** repo owner
**Inputs:** spike S-1 (Chrome honors a hand-installed device profile on an unmanaged Mac: `URLBlocklist` and `DnsOverHttpsMode=secure`), the origin setup (a shell hosts applier plus one Zen policy profile), charter rev 3.

## Context

The origin is a working personal block that has three layers: `/etc/hosts` (system-wide, exact names, locked with `schg`), a Firefox-family enterprise policy (`WebsiteFilter` and locked DoH to a filtered resolver) delivered as a System-scope `.mobileconfig`, and, from the spike, a Chromium policy delivered the same way. Its domain lists live inside the root script, and its identifiers are personal (a hand-picked identifier and hand-made UUIDs).

Forces:
- **Strangers must adopt it with one config edit and one CLI run.** The only human steps are approving the profile and one `sudo` command (macOS 11+ forbids silent profile install, D-08; the agent never runs sudo, D-07).
- **Two matching models.** Hosts matches exact names only. Browser policies match a domain plus its subdomains, and they take paths and exceptions. One user rule has to compile correctly to both models.
- **Root code is the attack surface.** Whatever root runs must not be steerable by a user-writable file beyond what is safe.
- **Testability.** The generators must be pure and deterministic, so that golden tests and the step-5 diff against the origin work.
- **The runtime uses only the standard library** (D-12): `tomllib`, `plistlib`, `uuid`. Cost is $0. The tool is macOS-only in v1, with a seam for other platforms.

## Decisions

### D1. Config schema: one TOML file, compiled to a normalized `BlockPlan`

Location: `~/.config/web-blocker/config.toml` (override with `--config`).

```toml
schema = 1                          # bump on breaking change; CLI refuses unknown

[profile]
identifier = "local.web-blocker"    # reverse-DNS root for PayloadIdentifiers (D4)
display_name = "web-blocker"

[dns]
provider = "cloudflare-family"      # "cloudflare-family" | "none" | "https://…/dns-query"

[layers]
hosts = true
firefox = ["zen", "firefox"]        # known keys: zen, firefox, librewolf
chromium = ["chrome"]               # known keys: chrome, brave, edge, arc

[block]
presets = ["adult", "social", "streaming", "youtube", "piracy"]
domains = []        # domain + all subdomains (browsers); apex + www (hosts)
hosts_extra = []    # extra exact names for hosts only (m.youtube.com, old.reddit.com)
urls = []           # browser-only path rules ("amazon.com/gp/video")

[allow]
domains = ["music.youtube.com", "player.vimeo.com"]   # browser exceptions; never emitted to hosts

[import]
stevenblack = []    # optional categories (hosts layer only, D-06): "porn", "gambling", …
```

- **Presets** are data files in the package (`presets/<name>.toml`). Each holds the same `domains`, `hosts_extra` and `urls` keys, so a preset is a partial config. The origin's rev-3 lists become the first presets, unchanged.
- **Compile step** (`config → BlockPlan`, pure): expand the presets, merge the user lists and imports, lower-case and IDNA-encode, dedupe, sort, and validate. Validation errors include: an `allow` name that would land in hosts; an invalid hostname; a URL rule with a scheme; an unknown browser key.
- **Semantics.** A `domains` entry `d` gives these outputs. Browsers: Firefox `*://d/*` and `*://*.d/*`; Chromium `d`, which covers subdomains. Hosts: `d` and `www.d`, plus that domain's `hosts_extra`, each as `0.0.0.0` and `::`. An `allow` entry gives Firefox `Exceptions`, Chromium `URLAllowlist`, and removal from hosts.

### D2. Layer adapter interface: pure `generate`, read-only `verify`

```python
class Layer(Protocol):
    name: str  # "hosts" | "firefox" | "chromium"

    def generate(self, plan: BlockPlan) -> list[Artifact]: ...  # pure: no I/O, deterministic bytes
    def verify(self, plan: BlockPlan, probe: Probe) -> list[Check]: ...  # read-only, never root


@dataclass(frozen=True)
class Artifact:
    relpath: str  # under the build dir
    content: bytes
    install: Literal["root-applier", "profile-approval"]
```

- **Browser families are data, not classes.** Each family is a table that maps a browser key to `(bundle_id, policy-key mapping)`. Adding a fork means adding one row and one golden test.
- **One browser profile, one approval.** All Firefox-family and Chromium-family payloads go into a single `web-blocker-browsers.mobileconfig`, one `com.apple.ManagedClient.preferences` payload per bundle id, `PayloadScope=System`, so the human approves once (Simplicity 3). The cost is that removal is all-or-nothing, which matches the friction goal.
- **Policy keys.** Firefox family: `EnterprisePoliciesEnabled`, `WebsiteFilter{Block,Exceptions}`, `DNSOverHTTPS{Enabled,ProviderURL,Locked,Fallback=false}`. Chromium family: `URLBlocklist`, `URLAllowlist`, `DnsOverHttpsMode=secure`, `DnsOverHttpsTemplates`. With `dns.provider = "none"`, no DoH keys are emitted.
- **`Probe`** wraps the read-only system queries so tests can fake them: `dscacheutil -q host`, `ls -lO /etc/hosts`, reads of `/Library/Managed Preferences/<bundle_id>.plist`, and an optional headless Chrome fetch.
- **`verify` levels.**
  - L1, *landed*: the managed-prefs plist holds the generated keys, and hosts names resolve to `0.0.0.0` with `schg` set.
  - L2, *enforced*: a behavioral probe, either Chrome headless returning `ERR_BLOCKED_BY_ADMINISTRATOR` (proven in S-1) or a resolver check.
  - L2 for the Firefox family is manual in v1, with a printed test URL and a screenshot as evidence.
- **Support matrix** (shipped in the README):
  - Verified: Chrome (S-1) and Zen (origin).
  - Unverified until a `verify` run passes on real hardware: Firefox, LibreWolf, Brave, Edge. These are labelled "expected to work".
  - Arc: "untested, may ignore policies".
- **Platform seam.** `Layer` and `BlockPlan` do not depend on the platform. Only `Probe` and the root applier are macOS-specific. A Linux port would supply its own probe and applier and reuse the generators.

### D3. Root applier contract: a generic shell script, root-owned, with strictly validated data input

The decision is **generic applier plus validated data** rather than a generated script with the data baked in (the origin's approach). The applier is reviewed once (`/security-review` and a Codex read-only review, D-13), and a list change never needs root code to be reinstalled or re-reviewed.

- **Install** (human, once, printed by the CLI):
  `sudo install -o root -g wheel -m 755 <pkg>/libexec/web-blocker-apply /usr/local/sbin/web-blocker-apply`
- **Commands:**
  - `web-blocker-apply apply <hosts-block-file> <sha256>` (the hash `web-blocker apply` printed; amended by spec 0018)
  - `web-blocker-apply remove`
  - `web-blocker-apply status` (status needs no root)
- **Guards:**
  1. It must run as root.
  2. Its own file must be root-owned and not group- or world-writable (as in the origin).
  3. It copies the input into a root-owned temporary file before reading it, to avoid a time-of-check/time-of-use race.
  4. Every line must match `^(0\.0\.0\.0|::) [a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$`, with a cap of 200k lines. Any violation aborts with no changes made.
  5. The begin and end markers must be balanced, or it aborts.
  6. On first run it takes a one-time backup to `/etc/hosts.before-web-blocker`.
  7. It replaces only the marked block, then `chflags schg` and flushes the DNS cache (`dscacheutil -flushcache`, then `killall -HUP mDNSResponder`).
  8. It is idempotent.
  9. Exit codes: 0 ok, 2 usage, 3 validation, 4 system state.
- **Threat bound.** Anyone who can write the input can at most add hosts lines that point names at `0.0.0.0` or `::`. They cannot run code as root or redirect a name to an attacker IP.
- **Markers:** `# >>> web-blocker` / `# <<< web-blocker`. The origin's own marked block is removed by hand in step 5 using the origin's documented rollback. There is no legacy code path.
- **The Python CLI never escalates.** `apply` writes the artifacts to `~/.local/state/web-blocker/build/`, opens the profile for approval, and prints the exact `sudo` line.

### D4. Identifiers and stable UUIDs

- `PayloadIdentifier`:
  - Top level: `<profile.identifier>.browsers`.
  - Per payload: `<profile.identifier>.browsers.<bundle_id>`.
- `PayloadUUID` = `uuid5(WEB_BLOCKER_NS, payload_identifier)`. `WEB_BLOCKER_NS` is a constant generated once and committed; it is not derived from the repo URL, so a rename can't change it.
- **Consequences.** Regenerating produces byte-identical profiles (golden tests and a clean diff). A reinstall replaces the same profile instead of adding a duplicate. Two users with the same identifier get the same UUIDs, which is harmless because UUIDs are only unique per device.
- No personal identifiers appear in the repo. The default `local.web-blocker` is generic.

### D5. Name (closes Q-01)

**Recommended:** repo `web-blocker`, Python package `web_blocker`, CLI `web-blocker`, root applier `web-blocker-apply`. The name continues from the charter and HANDOFF, and it doesn't collide with the origin's installed applier name.
**Alternative:** `macos-web-blocker`, which reads more clearly in GitHub search but is longer and would need renaming if the Linux seam is ever used. Repo topics (`macos`, `mobileconfig`, `enterprise-policy`) recover most of the search benefit.

## Options considered (the decisions with real alternatives)

| Decision | Chosen | Rejected | Why |
|---|---|---|---|
| Config format | TOML (stdlib `tomllib`) | YAML; JSON | YAML needs a dependency; JSON has no comments. TOML wins on Simplicity 3 and Reuse 3. |
| Root applier | generic applier plus validated data | data baked into a generated script (origin) | Baked data means re-review and reinstall on every list edit. Generic wins on Rigor 3 and Durability 3. |
| Browser profiles | one combined profile | one profile per browser | Per-browser means N approvals and N removals. Combined wins on Simplicity 3 and adoption. |
| UUIDs | `uuid5` from a fixed namespace | `uuid4` at generate time | Random UUIDs break determinism and pile up duplicate profiles. |
| Layers | `Protocol` plus data tables | a class per browser | Forks differ only by bundle id, so tables are enough. |

## Consequences

- **Easier:**
  - Golden-file tests for every artifact.
  - Adding a browser fork is one row.
  - List edits need no new root code.
  - The step-5 migration diff is mechanical.
- **Harder:**
  - The compile step owns subtle semantics: hosts versus wildcard, and `allow` conflicts. It needs the most tests (S1).
  - The combined profile can't be partially removed.
- **Migration delta (needs a DoD wording check).** D1 semantics emit a small **superset** of the rev-3 output: `www.youtu.be` in hosts, and the apex `youtube-nocookie.com` and `youtubekids.com` in browser rules. That conflicts with the DoD line "diff empty except identifiers". Either keep D1 and amend that line to "except identifiers and listed supersets", or add a per-preset `no_www` flag to reproduce rev 3 exactly. **Recommended:** amend the DoD (Simplicity 3, and the superset only blocks more of what was already intended).
- **Revisit:** Arc policy support; the Firefox-family behavioral probe (L2 automation); a `schema = 2` migration path once there are users.

## Action items
1. [x] User OK on D1–D5 + migration delta (C-06).
2. [ ] Step 3 skeleton: package layout `src/web_blocker/{config,plan,layers/,probe,cli}.py`, `libexec/web-blocker-apply`, `presets/`, and generate `WEB_BLOCKER_NS`.
3. [ ] S1 spec covers the compile-step semantics table (D1) as test cases.
