# 0006 stevenblack-import
**Why:** Curated presets cover a few big sites; whole categories (porn, gambling, ...) need a maintained list. StevenBlack/hosts publishes per-category lists. Importing them into the hosts layer (ADR-0001 D6) gives broad coverage without hand-curation, while `apply` stays offline and reproducible (D-23).

**What:**
- Config: `[import] stevenblack = ["porn", ...]`, categories `fakenews`, `gambling`, `porn`, `social` (StevenBlack `alternates/<cat>-only/hosts`). Unknown category → config error.
- Pin: `web_blocker/imports.py` holds `STEVENBLACK_TAG` (a release tag) and the sha256 of each category file at that tag. Bumping either is a reviewed PR; nothing tracks `master`.
- `web-blocker import update [--config]`: for each configured category, download `https://raw.githubusercontent.com/StevenBlack/hosts/<tag>/alternates/<cat>-only/hosts` (https only, timeout), check the sha256 against the pin, and write it atomically to `$XDG_CACHE_HOME/web-blocker/stevenblack/<tag>/<cat>.hosts` (else `~/.cache/...`). A hash mismatch writes nothing and exits 2. It's the only command that uses the network.
- `apply` / `verify` read only the cache. A configured category that isn't cached (or whose cached file no longer matches the pin) → exit 2 with "run `web-blocker import update`". `rollback` never needs the cache.
- Parsing: take `0.0.0.0 <name>` lines, drop trailing comments, normalize with `normalize_host`; names that fail (e.g. `_` in a label, `0.0.0.0`) are skipped and counted, never fatal. Imported names minus `allow.domains` minus curated names go to the plan as `imported_names`.
- Hosts layer: curated names keep `0.0.0.0` + `::` lines; imported names emit `0.0.0.0` only (as StevenBlack ships). Browser profiles are unchanged (imports are hosts-only).
- Size: if the block exceeds the applier cap (200 000 lines), `apply` exits 2 naming the cap and writes nothing; the applier itself is unchanged.

**Out of scope:** Other list sources; IPv6 lines for imports; scheduled updates; changing the root applier.

**Acceptance criteria:**
- [x] Config accepts `[import] stevenblack`; unknown category is a config error
- [x] `import update` writes the cache only when the sha256 matches the pin; mismatch → exit 2, no file
- [x] Parsing keeps valid names, skips and counts invalid ones, ignores comments and non-`0.0.0.0` lines
- [x] Imported names: minus allow, minus curated; emitted as `0.0.0.0` only; hosts verify matches
- [x] `apply` / `verify` with a missing or tampered cache → exit 2 mentioning `import update`; `rollback` still works
- [x] Block over 200 000 lines → `apply` exit 2, nothing written
- [x] Pins cover every category and the tag is a release tag (not `master`)
- [x] No network in tests (fake fetcher); gate green

**Status:** implemented on `feat/0006-stevenblack-import`; smoke-run 2026-12-04: real lists at 3.16.135 match pins, all 4 categories + youtube preset = 89 565 lines
