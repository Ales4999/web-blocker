# 0013 removal-lock-and-allow
**Why:** Docs audit (2026-12-05, D-31):
- #8: the docs claim that removing the profile needs an admin password. Apple ties that to `PayloadRemovalDisallowed`, which the profile never set, so a profile installed by hand could be removed without one. The threat model depends on that claim.
- #5: `[allow] domains` removed only the exact name from the hosts block. Allowing `d.com` left `www.d.com` and `m.d.com` blocked in Safari, while browsers allowed every subdomain.

**What:**
- Profile envelope: `PayloadRemovalDisallowed: true`. The golden profile is regenerated, and that key is the only difference.
- Plan: an allowed domain removes itself and all its subdomains from the hosts names and from the imported names. Browser output is unchanged.
- Docs: the README config table row, the learn pages (envelope step and allow answer).

**Out of scope:** `::` lines for imported names (audit #6: it doubles the size of the import against `MAX_LINES`; documented in spec 0015). The other docs wording items are spec 0015.

**Acceptance criteria:**
- [x] Tests: allow removes subdomains from hosts and imports and leaves similar names alone (`notd.com`); the profile has `PayloadRemovalDisallowed` true
- [x] Golden profile diff = that one key; golden hosts unchanged
- [x] Gate green
- [ ] Maintainer re-approves the updated profile and checks that removing it asks for a password

**Status:** implemented on `feat/0013-profile-allow`
