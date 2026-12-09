# web-blocker

**Status: 0.1.0, first release. Works end to end on macOS 26 with Zen and Chrome; the install guide has not yet been tested on a fresh account.**

Layered website blocking for macOS, built from one TOML config. You list what to block; `web-blocker` generates:

- a block for `/etc/hosts` (every app, Safari included), written by a small root script that checks its input and locks the file
- one configuration profile with browser policies for Firefox-family (Firefox, Zen, LibreWolf) and Chromium-family (Chrome, Brave, Edge, Arc) browsers, optionally locking their DNS to a filtering provider

The tool never asks for your password. It prints the `sudo` lines (the first time, two install lines and then, on a second `apply`, one more; one after that) and opens the profile; you run and approve them. Undoing the block needs an admin password, which is the point: it's friction that outlasts an urge. New to these terms? The hosts file is a text file macOS checks before looking a name up on the internet; a configuration profile is a settings file you approve in System Settings. The [glossary](docs/learn/README.md#glossary) explains the rest. See [What each layer stops](#what-each-layer-stops) and [docs/hardening.md](docs/hardening.md) for what it doesn't stop.

## Requirements
- macOS, and an admin password (for the profile and the `sudo` lines). Tested on macOS 26 with Zen and Chrome; macOS 11 or later and the other listed browsers are expected to work but untested.
- [uv](https://docs.astral.sh/uv/) (it fetches Python 3.11+ if you don't have it). To install it, run `curl -LsSf https://astral.sh/uv/install.sh | sh` (or `brew install uv`), then open a new Terminal window.
- git, to clone this repository. If you don't have it, macOS offers to install it the first time you run `git`.

Every command below goes in Terminal (Applications > Utilities > Terminal).

## Install
```sh
git clone https://github.com/al-espinosa/web-blocker.git
cd web-blocker
uv tool install .
web-blocker --version
```

The last line prints a version number. If it says `command not found: web-blocker`, run `uv tool update-shell` and open a new terminal.

## Quick start
1. Create the config file:

   ```sh
   mkdir -p ~/.config/web-blocker
   touch ~/.config/web-blocker/config.toml
   open -e ~/.config/web-blocker/config.toml
   ```

2. Paste this, keep the browsers you use, and save. Every key, its values and defaults are in the [config reference](docs/config.md).

   ```toml
   schema = 1

   [layers]
   hosts = true
   firefox = ["firefox"]
   chromium = ["chrome"]

   [block]
   presets = ["social", "youtube"]
   domains = ["news.ycombinator.com"]

   [allow]
   domains = ["music.youtube.com"]
   ```

3. Build the block: `web-blocker apply`. It writes the files to `~/.local/state/web-blocker/build/`, opens the profile, and prints numbered steps: the `sudo` lines first, then the profile. Steps 4 and 5 below are the same steps, in the same order.
4. Run the `sudo` lines that `apply` printed, one at a time, in order, copied exactly. When asked, type your admin password; Terminal shows nothing while you type. The first time (and after each update of the tool), `apply` prints only the two install lines: they create `/usr/local/sbin` if needed and install the root script at `/usr/local/sbin/web-blocker-apply`. Run them, then run `web-blocker apply` again: it checks the installed script and only then prints the line that writes the hosts block. Run that line too. If `apply` refuses to print these lines because `/usr/local/sbin` or a folder above it isn't root-owned, is writable by others, or is a symlink (common on Intel Macs with Homebrew), or because a file carries an ACL entry that grants access, see [hardening](docs/hardening.md#6-the-install-folder).
5. Approve the profile: System Settings > General > Device Management (macOS 13–14: System Settings > Privacy & Security > Profiles; macOS 11–12: System Preferences > Profiles), select the profile named `web-blocker: browser policies`, Install, enter your password. If no profile is waiting there, run `open ~/.local/state/web-blocker/build/web-blocker-browsers.mobileconfig` and look again.
6. Quit and reopen your browsers (they read policies at start-up).
7. Check: `web-blocker verify`. Every check line should start with `ok`, then a `N/N checks passed` total. The count depends on your config; the one above gives 8:

   ```text
   ok   hosts block present
   ok   hosts block matches plan
   ok   hosts locked: flags: schg
   …
   ok   policy landed: firefox

   8/8 checks passed
   ```

   A `FAIL` on a `hosts block` line means step 4 wasn't run (or ran on an older build: run `apply` again and its new `sudo` line). A `FAIL` on `hosts locked` means the lock was cleared: run the `sudo` line again. A `FAIL` on a `resolves to 0.0.0.0` line with the hosts lines `ok` usually means a stale DNS cache or a VPN; wait a minute or turn the VPN off, then check again. A `FAIL` on `policy landed` means the profile isn't approved yet (step 5) or is from an older build. `verify` exits 1 if any check fails.

## What each layer stops
| Layer | Stops | Doesn't stop | Undo needs |
|---|---|---|---|
| Hosts file | the listed names (each domain, its `www.` name, preset extras) in every app, Safari included | subdomains not listed; new mirror sites; apps that use their own DNS (DNS-over-HTTPS) | admin password (`sudo`) |
| Browser profile | each domain with all its subdomains, plus URL prefixes, in the listed browsers | browsers not in the config; Safari (no URL-block policy) | admin password (remove the profile) |
| Browser DNS (`[dns] provider`) | whole categories (e.g. adult) in the listed browsers, setting locked | Safari and other apps | admin password (remove the profile) |

Safari is covered by the hosts file only; add Screen Time's content filter for categories ([hardening](docs/hardening.md)). Nothing here covers other devices, VPNs or proxies that bypass the system resolver, or an admin who removes the block.

## Changing the block
Edit the config, run `web-blocker apply` again, and follow its steps in order: the printed `sudo` line (three lines if an update of web-blocker changed its root script), then approve the updated profile and restart your browsers. Then `web-blocker verify`. Use `web-blocker apply --no-open` to regenerate the files without opening the profile.

## Rollback
`web-blocker rollback` prints the two steps and changes nothing:
1. `/usr/bin/sudo /usr/local/sbin/web-blocker-apply remove` removes the hosts block and leaves the file unlocked (with no block present it changes nothing).
2. Remove the "web-blocker: browser policies" profile in System Settings > General > Device Management (macOS 13–14: System Settings > Privacy & Security > Profiles; macOS 11–12: System Preferences > Profiles).

If the root script or its folder can't be trusted (missing, not root-owned, writable by others, a symlink), `rollback` prints only step 2, says why, and exits 2; see [hardening](docs/hardening.md#6-the-install-folder).

Then restart your browsers. To uninstall the tool too: `uv tool uninstall web-blocker` and `/usr/bin/sudo rm /usr/local/sbin/web-blocker-apply`. These stay until you delete them: your config (`~/.config/web-blocker/`), the build folder (`~/.local/state/web-blocker/`), the import cache (`~/.cache/web-blocker/`) and `/etc/hosts.before-web-blocker`, the copy of your hosts file from before the first block (root-owned).

## With a coding agent
[docs/agents.md](docs/agents.md) shows how to hand this to Claude Code or another agent. The agent writes the config and runs the CLI; it never runs `sudo` or installs profiles.

## Hardening
An admin can undo every layer. [docs/hardening.md](docs/hardening.md) covers the steps that make undoing harder: a standard daily account, Screen Time for Safari, and the trade-offs of the hosts lock and locked DNS.

## How it works
[docs/learn/README.md](docs/learn/README.md) explains why each layer works, with labs you can run without installing anything: what happens between typing a URL and seeing a page, how the root script edits `/etc/hosts` safely, and how a configuration profile becomes a browser rule.

## Exit codes
`web-blocker`: `0` ok · `1` `verify` found a failing check · `2` usage, config or import error, or `apply` or `rollback` refused to print the hosts `sudo` lines (unsafe install folder or root script, an ACL that grants access, hosts block too large).

The root script `web-blocker-apply`: `0` ok · `2` usage, not run as root, missing input or malformed checksum · `3` input refused, nothing changed (checksum mismatch, too large, invalid line) · `4` `/etc/hosts` in an unsafe state, could not be replaced (left unchanged), or written but not locked (the message says which).

## Contributing
See [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md). Design decisions are in [docs/adr/0001-architecture-foundations.md](docs/adr/0001-architecture-foundations.md). Security reports: [SECURITY.md](SECURITY.md).

## License
[MIT](LICENSE).
