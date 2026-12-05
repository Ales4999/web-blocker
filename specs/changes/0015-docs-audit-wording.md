# 0015 docs-audit-wording
**Why:** The cold audit of the README and learn pages (2026-12-05, D-31) found wording that doesn't match the code or the vendors' docs. The code fixes are in specs 0010 (temp files), 0013 (profile removal, allow) and 0014 (atomic write). This spec fixes the remaining wording.

**What:**
- #4 Chromium URL filters: the more specific filter wins, and allow wins only on a tie (Google's URL filter format), in both learn pages.
- #6 Names from `[import]` get only a `0.0.0.0` line, so they may still be reachable over IPv6 (website-blocking).
- #7 The Chrome payload *contains* `URLBlocklist`; keys are stored in alphabetical order.
- #9 The macOS 11–12 settings path, System Preferences > Profiles (README step 4).
- #10 Firefox reads policies at start-up; Chromium can refresh while running; restarting is the reliable way.
- #11 `verify` prints check lines plus an `N/N checks passed` total.
- #12 A `[profile] identifier` row in the README config table.
- #13 Drop the unsourced pref name and start-up timing for Firefox and hosts; cite Mozilla's DoH docs.

**Out of scope:** #3 (`set -e` inside `$(…)`): moot after spec 0010, since `read_input` no longer runs in a subshell. Website-blocking line 207 is already changed by 0013 and is still accurate for its example (the allowed host is more specific). Real-Mac tests of Chromium with a hand-installed profile on a Mac with no MDM: step 6.

**Acceptance criteria:**
- [x] Each item above is changed at the line the audit cited
- [x] Every new claim is checked against the code (config.py default identifier, spec 0006 for import lines) or cites a source
- [x] Gate green (test_docs: links, commands, TOML)

**Status:** implemented on `docs/0015-audit-wording`
