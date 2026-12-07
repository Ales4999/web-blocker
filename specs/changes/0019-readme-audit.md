# 0019 readme-audit
**Why:** Plan step 7. The cold audit of the README (TRAIL D-38: 34 claims, 9 false, 2 unsupported) left 8 findings after spec 0017, plus 2 copies of fixed claims elsewhere. A public README must not state what the code doesn't do.

**What:**
- #1 "the one `sudo` command" (README:10, 13) → the `sudo` lines: three the first time, one after that.
- #2 The profile step names only the macOS 15+ path. Add macOS 13–14 (System Settings > Privacy & Security > Profiles) next to 11–12, in the CLI's printed steps (`cli.py` DEVICE_MANAGEMENT, used by `apply` and `rollback`), README, SKILL.md, docs/agents.md, docs/hardening.md.
- #3 Verify sample says `7/7`; the Quick start config gives 8 checks → show `8/8` and say the count depends on the config.
- #4 The FAIL map names only `hosts` lines; also the `resolves to` lines (DNS cache, VPN) and `hosts locked` (someone cleared the flag).
- #5 "Changing the block" order → the printed order: `sudo` line(s) first, then the profile.
- #6 Exit codes: `2` also when `apply` refuses (unsafe install folder, block too large); add the root script's codes (0, 2, 3, 4).
- #7 Uninstall lists what stays: config, build folder, import cache, `/etc/hosts.before-web-blocker`.
- #8 "macOS 11 or later" is untested → state what was tested (macOS 26 with Zen and Chrome) and that 11+ is expected, not tested. Firefox-family and Chromium-family browsers other than those are untested too (audit's weakest premise: LibreWolf).
- #9 Leftover copies of fixed claims: SKILL.md "only command that uses the network" → "only command that downloads anything"; config.py docstring "all errors are reported at once" → per stage.
- #10 Cold-audit rerun (P-27): README install-folder refusal reasons, "three lines" only when the root script changed, root-script exit 2/4 cases, rollback when no block, Safari = no URL-block policy; concepts.md hosts example header, Linux policy files, uv_build fetch, imported lists IPv4 only.

**Out of scope:** Testing on macOS 11–15 or other browsers (needs hardware/accounts; README says untested instead).

**Acceptance criteria:**
- [ ] Red-first test: `apply` and `rollback` print the macOS 13–14 profile path
- [ ] Each of #1–#9 fixed at every site listed in the audit (README line refs in TRAIL D-38)
- [ ] Gate green on ubuntu and macOS CI
- [ ] Rerun cold audit on the README finds none of these again

**Status:** in progress on `docs/0019-readme-audit`
