# 0021 known-limits
**Why:** Plan step 8 gate. Codex's final read-only review of main 57b8500 (TRAIL P-30) reported two issues; the human accepted both as known risks (D-44): each needs a program running as the user that can already change the user-owned package or config, which hardening.md already names as out of reach.

**What:**
- hardening.md, "what no printed command can defend against": name both cases.
  - #1 (Codex H) ACL added to the package's applier between `apply`'s check and the install line; `install` copies it to the root copy.
  - #2 (Codex M) config edited between the first and second `apply` (two-run install, spec 0020); the second run hashes the weaker block.

**Out of scope:** code changes (root-only staging install, carrying the first run's digest). Revisit if the threat model widens.

**Acceptance criteria:**
- [x] hardening.md names both cases
- [ ] Gate green; human merges

**Status:** in progress on `docs/0021-known-limits`
