# 0002 hosts-layer
**Why:** The hosts layer is the system-wide base of the block. It needs the config, the presets and the compile step that every other layer reuses, plus the only root-run code in the project.

**What:**
- `config.py`: load `config.toml` (ADR-0001 D1) into a typed `Config`, collecting every validation error with its key path. Unknown keys and `schema != 1` are errors.
- `presets/{adult,social,streaming,youtube,piracy}.toml`: the origin's rev-3 lists. Each holds `domains`, `hosts_extra` and `urls`.
- `plan.py`: `compile_plan(config) -> BlockPlan`. Pure: it expands presets, merges the user lists, lower-cases, IDNA-encodes, dedupes, sorts and validates.
- `layers/__init__.py`: `Layer` protocol, `Artifact`, `Check` (D2).
- `layers/hosts.py`: `HostsLayer.generate` → `hosts-block.txt` (`0.0.0.0 <name>` and `:: <name>` lines, sorted, no markers); `HostsLayer.verify` (L1) against a `Probe`.
- `probe.py`: `Probe` protocol and `MacProbe`, read-only (`/etc/hosts` contents, `ls -lO` flags, `dscacheutil -q host`).
- `src/web_blocker/libexec/web-blocker-apply` (shipped as package data): generic root applier per D3 (`apply <file>`, `remove`, `status`).

**Semantics (D1, as tests):**
| Input | hosts | browsers (plan fields, emitted in S2/S3) |
|---|---|---|
| `domains = ["d.com"]` | `d.com`, `www.d.com` | `block_domains` has `d.com` |
| `hosts_extra = ["m.d.com"]` | `m.d.com` | nothing |
| `urls = ["d.com/path"]` | nothing | `block_urls` has `d.com/path` |
| `allow.domains = ["x.d.com"]` | `x.d.com` removed if present | `allow_domains` has `x.d.com` |
| `"D.COM"`, `"bücher.de"` | `d.com`, `xn--bcher-kva.de` | same normalization |
| `"https://d.com"` in domains, `"https://d.com/x"` in urls | validation error | |
| `"bad_name"`, `"-a.com"`, `"localhost"` | validation error | |
| unknown preset or browser key | validation error | |

Resolved ambiguity in D1: an `allow` name is **removed** from the hosts output (it never makes the config invalid), so users can carve exceptions out of presets they can't edit.

**Out of scope:** Firefox/Chromium profile generation (S2/S3), CLI `apply`/`verify`/`rollback` and StevenBlack import (S4). L2 behavioral probe. Root side effects (`chflags`, DNS flush, owner checks) run only as root: verified by hand in step 5, not in CI.

**Acceptance criteria:**
- [x] Every row of the semantics table is a test
- [x] The rev-3 presets compile to a hosts set that equals the origin's rev-3 hosts names plus exactly one superset name, `www.youtu.be` (the `www.` twin of the `youtu.be` domain rule)
- [x] `generate` is deterministic: same config gives byte-identical output (golden file)
- [x] Applier: rejects any line outside the D3 regex, more than 200k lines, unbalanced or duplicate markers (exit 3 or 4, file unchanged); replaces only the marked block; idempotent; one-time backup; `remove` deletes only the block; `status` works without root
- [ ] Applier refuses root mode from a non-root-owned or group/world-writable file (manual check, step 5)
- [x] `verify` reports block present and matching, lock flag, and sample names resolving to `0.0.0.0`, using a fake probe in tests
- [ ] shellcheck clean; gate green; no personal identifiers

**Status:** implemented on `feat/0002-hosts-layer`; shellcheck runs in CI; root-mode checks pending step 5
