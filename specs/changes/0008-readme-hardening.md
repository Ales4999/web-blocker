# 0008 readme-hardening
**Why:** Charter DoD needs a README a stranger can follow verbatim (install, what each layer stops and doesn't, rollback, hardening) and a LICENSE. S6 is split: this is S6a; the learn track (docs/learn/, adapted vault notes) is S6b and waits for the human's pick of notes.

**What:**
- `README.md`: what it is, requirements (macOS 11+, uv, admin password), install from a clone (`uv tool install .`), quick start (example config → `web-blocker apply` → approve profile → printed `sudo` lines → restart browsers → `web-blocker verify`), what each layer stops and doesn't (table), changing the block, rollback, using it with an agent (link docs/agents.md), hardening (link), limits, license. Status line stays "pre-release".
- `docs/hardening.md`: threat model (friction, not a lock against an admin); standard daily account + separate admin (the only real lock); Screen Time for Safari with a passcode someone else holds; hosts `schg` lock and what it breaks (tools that write hosts: unlock with `remove`, reapply); `Fallback: false` / secure DoH side effects (captive portals, provider outage); what an admin can still undo.
- `LICENSE`: MIT, copyright "The web-blocker contributors" (no personal names in the repo).
- `tests/test_docs.py`: README and hardening stay true to the code.

**Out of scope:** docs/learn/ (S6b); the fresh-account verbatim run and fresh-eyes review (step 6); screenshots.

**Acceptance criteria:**
- [x] Every ```toml block in README.md and docs/hardening.md passes `parse_config` and `compile_plan`
- [x] Every `web-blocker …` command named in them parses
- [x] Every relative Markdown link in them points to an existing file
- [x] README has sections: Install, Quick start, What each layer stops, Rollback, Hardening, License
- [x] LICENSE is MIT and names no person
- [x] No personal identifiers (PII scan clean)
- [x] Gate green

**Status:** implemented on `feat/0008-readme-hardening`
