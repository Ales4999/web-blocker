# 0020 root-path-gaps
**Why:** Plan step 7. A Codex read-only re-review after spec 0018 (TRAIL P-27) still said "not safe to publish": 2 high, 3 medium. Threat model as in 0018: a program running as the user tries to get code run as root, make root write a different block, or leave `/etc/hosts` unlocked.

**What:**
- #1 (H) `rollback` printed the root `remove` line with no checks. It now runs the install-folder check and needs the installed applier to be a root-owned regular file with one link, no group/other write and no allow ACL (bytes may be an older release). Otherwise it prints only the profile step, explains on stderr and exits 2.
- #2 (H) macOS `install` copies *into* a folder when the destination is a symlink to one, leaving the link. `apply` now refuses (exit 2, no hosts `sudo` lines) when `/usr/local/sbin/web-blocker-apply` exists but isn't a regular file. This supersedes 0018 #1 for symlinks: they are refused, not reinstalled over.
- #3 (M) The applier's write transaction also ignores `TSTP` and `QUIT`, so job control can't stop it between unlock and lock.
- #4 (M) The applier exits 4 if `/etc/hosts` has an "allow" ACL entry (macOS, `ls -lde`, fails closed).
- #5 (M) Config strings (`[profile] display_name`, `identifier`) must be printable, so a config edit can't forge extra lines in the printed steps.
- Round 3 (Codex, last review round; human chose "fix all 4", TRAIL P-28):
  - #6 (H) macOS `install` copies the source ACL to the root copy. `apply` refuses the install lines (exit 2) if the package's applier has an allow ACL.
  - #7 (M) A run that prints install lines prints no apply line; the next `web-blocker apply` checks the installed copy first. A failed install can't lead the admin to run the old file.
  - #8 (M) The applier also checks `/private/etc`, `/private` and `/`: root-owned, no group/other write, not a symlink, no allow ACL (exit 4). Test mode checks the ACL of its own folder.
  - #9 (M) Config and import error text is printed with control characters escaped.
- Docs: hardening.md (sections on printed lines and 6), SKILL.md build and rollback steps.

**Out of scope:** README wording for the rollback refusal and the two-run install (#7) (README lines are being changed in #21; follow-up after it merges). Codex M2 from 0018 (FIFO, accepted, C-17).

**Acceptance criteria:**
- [x] Red-first tests for #1, #2, #4 (macOS), #5, #6, #7, #8 (macOS), #9; #3 and #8 root mode pinned by source tests
- [ ] Gate green on ubuntu and macOS CI
- [ ] PR has a security note; human reviews the libexec diff
- [ ] Maintainer reinstalls the applier (printed lines), applies, `verify` passes, and `rollback` prints both steps

**Status:** in progress on `fix/0020-root-path-gaps`
