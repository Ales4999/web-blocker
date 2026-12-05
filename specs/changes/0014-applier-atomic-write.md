# 0014 applier-atomic-write
**Why:** Security review and docs audit (2026-12-05) both found that `write_hosts` ran `chflags noschg` and then `cat new > /etc/hosts`, which empties the file and then refills it. A full disk, a crash or Ctrl-C between those steps left `/etc/hosts` partly written and unlocked. The learn page's claim that it "writes it in one go" was false.

**What:**
- `write_hosts`: ignores INT, TERM and HUP. It sets the temp file to mode 644 (and root:wheel as root), clears `schg`, and replaces `/etc/hosts` with `mv -f`, a rename within one folder. If `mv` fails, it puts back the lock the file had before and exits 4 with "it is unchanged".
- As root, temp files go in `/private/etc` (root-only, and the same folder as the hosts file) instead of `/tmp`. Test mode already used the hosts file's folder.
- Learn page: the write step describes the rename.

**Out of scope:** refusing an input file not owned by the caller (review low, only matters with a NOPASSWD sudoers rule, which the docs don't set up); keeping extended attributes or ACLs on `/etc/hosts` (the rename replaces the file; macOS ships it without ACLs).

**Acceptance criteria:**
- [x] Tests: apply and remove replace the file by rename (new inode), mode 644, content right; the existing temp-file and marker tests still pass
- [x] `bash -n` clean; gate green
- [ ] Security note in the PR; human review before merge (root-run code)
- [ ] Maintainer's next `sudo … apply` succeeds and `web-blocker verify` passes (the root-only steps — chown, chflags, stat flags — run only as root)

**Status:** implemented on `fix/0014-applier-write`
