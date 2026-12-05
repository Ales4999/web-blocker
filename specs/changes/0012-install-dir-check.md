# 0012 install-dir-check
**Why:** Security review (2026-12-05, medium): the install step and `_applier_current` compare only the file's bytes. If `/usr/local/sbin` or a folder above it is writable by the user, as on Intel Macs where Homebrew owns `/usr/local`, a program running as the user can replace `web-blocker-apply`, and the next `sudo` runs its code as root. Separately, a Mac without `/usr/local/sbin` fails the printed `install` line.

**What:**
- `cli.unsafe_install_dir(target)`: returns the first existing folder above the target that is not owned by root or is writable by group or others. Missing folders are skipped.
- `apply`: when that check fails, it still writes the build files, prints the profile step, prints no hosts `sudo` lines, explains on stderr and exits 2. Otherwise the install step starts with `sudo install -d -o root -g wheel -m 755 /usr/local/sbin`.
- `Env.unsafe_dir` makes the check replaceable in tests.
- Docs: README step 5, hardening §6 "The install folder", SKILL.md relay step, the learn page's root-copy step.

**Out of scope:** a different install folder for Homebrew-owned `/usr/local` (open an issue if needed). The applier lows are spec 0014.

**Acceptance criteria:**
- [x] Tests: the folder is created before the install; refusal when the folder is unsafe (exit 2, no `sudo` lines, files built); the function flags a group-writable folder and a non-root owner, and accepts `/usr/bin`
- [x] On this Mac `unsafe_install_dir(/usr/local/sbin/web-blocker-apply)` is `None`
- [x] Gate green

**Status:** implemented on `fix/0012-install-dir`
