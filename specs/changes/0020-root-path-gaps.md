# 0020 root-path-gaps
**Why:** Plan step 7. A Codex read-only re-review after spec 0018 (TRAIL P-27) still said "not safe to publish": 2 high, 3 medium. Threat model as in 0018: a program running as the user tries to get code run as root, make root write a different block, or leave `/etc/hosts` unlocked.

**What:**
- #1 (H) `rollback` printed the root `remove` line with no checks. It now runs the install-folder check and needs the installed applier to be a root-owned regular file with one link, no group/other write and no allow ACL (bytes may be an older release). Otherwise it prints only the profile step, explains on stderr and exits 2.
- #2 (H) macOS `install` copies *into* a folder when the destination is a symlink to one, leaving the link. `apply` now refuses (exit 2, no hosts `sudo` lines) when `/usr/local/sbin/web-blocker-apply` exists but isn't a regular file. This supersedes 0018 #1 for symlinks: they are refused, not reinstalled over.
- #3 (M) The applier's write transaction also ignores `TSTP` and `QUIT`, so job control can't stop it between unlock and lock.
- #4 (M) The applier exits 4 if `/etc/hosts` has an "allow" ACL entry (macOS, `ls -lde`, fails closed).
- #5 (M) Config strings (`[profile] display_name`, `identifier`) must be printable, so a config edit can't forge extra lines in the printed steps.
- Docs: hardening.md section 6, SKILL.md rollback step.

**Out of scope:** README wording for the rollback refusal (README lines are being changed in #21; follow-up after it merges). Codex M2 from 0018 (FIFO, accepted, C-17).

**Acceptance criteria:**
- [x] Red-first tests for #1, #2, #4 (macOS), #5; #3 pinned by a source test
- [ ] Gate green on ubuntu and macOS CI
- [ ] PR has a security note; human reviews the libexec diff
- [ ] Maintainer reinstalls the applier (printed lines), applies, `verify` passes, and `rollback` prints both steps

**Status:** in progress on `fix/0020-root-path-gaps`
