# 0010 applier-tmp-cleanup
**Why:** `web-blocker-apply` leaves two temporary files behind on every `apply` (a copy of the block and the new hosts file; in `/tmp` when run as root). `new_tmp` and `read_input` are called inside `$(…)`, so `TMP_FILES+=` runs in a subshell and the parent's EXIT trap never removes them (TRAIL D-29).

**What:**
- `libexec/web-blocker-apply`: `new_tmp` and `read_input` set a global (`REPLY`, `DATA`) in the parent shell instead of printing a path through command substitution, so every temp file is registered with the EXIT trap. No other behaviour change.
- `tests/test_applier.py`: no `web-blocker.*` temp file remains after `apply` (success), `apply` with invalid input, or `remove`.

**Out of scope:** other hardening findings (separate specs); moving temp files out of `/tmp`.

**Acceptance criteria:**
- [x] Red-first test reproduces the leak in test mode
- [x] No temp files remain after apply, failed apply, remove
- [x] Existing applier tests unchanged and green
- [ ] Security note in the PR (root-run code); human review before merge
- [x] Gate green

**Status:** implemented on `fix/0010-applier-tmp`
