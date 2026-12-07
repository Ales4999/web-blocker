# 0018 pre-public-hardening
**Why:** Plan step 7. The `/security-review` (TRAIL D-38) and a Codex read-only review of the applier (D-39) both said "not safe to publish". Threat model: a program running as the user tries to get code run as root, weaken the block silently, or leave `/etc/hosts` unlocked, between `web-blocker apply` and the human's `sudo` lines. Decisions: C-17.

**What:**
- #1 Install path (Codex H1, H2; security M3): `unsafe_install_dir` checks every existing folder from the target up with `lstat`. A folder is unsafe if it is a symlink, isn't root-owned, is group/other-writable, or has an ACL entry that allows anything (macOS `ls -lde`). The installed applier counts as current only if it is a regular file (not a symlink), root-owned, not group/other-writable, has one link, has no allow ACL, and has the same bytes as the package copy. Otherwise `apply` prints the install lines, and those replace it.
- #2 Printed commands use absolute paths: `/usr/bin/sudo`, `/usr/bin/install` (Codex H3). The same goes for `rollback`.
- #3 Checksum (Codex M1, C-17): `apply` prints `… web-blocker-apply apply <file> <sha256>`, where the hash is the SHA-256 of the hosts block it built. The applier requires the hash (64 lowercase hex characters, else exit 2). It copies the input, and if the copy's hash differs it exits 3 and changes nothing. A program that edits the file after `apply` printed the hash can no longer make the block weaker or different. Libexec change: needs a security note and human review.
- #4 Applier input: the copy is capped at 64 MiB (security low #5); a `grep` failure in the line check is an error, not "0 invalid lines" (Codex L1); a failed `chflags schg` after the write says the file is unlocked and exits 4 (security low #7).
- #5 CLI: refuse to print steps for a build path that contains non-printable characters (exit 2, security low #8). The build folder is created with mode 0700 (security low #9).
- #6 Docs: hardening threat model gains "what the checks cover and what they can't". A program running as you can change your shell so `sudo` runs something else, or change the package itself, and no printed command defends against that. Also: never use `sudo -E`; read the payload list in the profile approval dialog (security M2). SKILL.md, ADR-0001 D3 (amendment line) and the learn page show the new `apply <file> <sha256>` form.

**Out of scope:** Codex M2 (FIFO swap race hangs apply: the user only stalls their own run; accepted as known, C-17). The remaining README audit findings (spec 0019). Publishing the applier hash with releases (step 8).

**Acceptance criteria:**
- [x] Red-first tests for #1 (symlinked folder, allow-ACL folder, symlinked or hard-linked or non-root applier → install lines), #2, #3 (missing/malformed hash exit 2; mismatch exit 3 and hosts unchanged; match applies), #4 (oversize input exit 3), #5
- [x] The CLI's printed hash equals `shasum -a 256` of the built file
- [x] Gate green on ubuntu and macOS CI
- [x] PR has a security note; human reviews the libexec diff
- [x] Maintainer runs the new install + apply lines on their Mac and `verify` passes

**Status:** done: PR #20 merged (cae2262); maintainer ran install + apply, `verify` passed (2026-12-07)
