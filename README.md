# web-blocker

**Status: pre-release (0.1.0.dev). Works end to end; the install guide is still being tested on a fresh account.**

Layered website blocking for macOS, built from one TOML config. You list what to block; `web-blocker` generates:

- a block for `/etc/hosts` (every app, Safari included), written by a small root script that checks its input and locks the file
- one configuration profile with browser policies for Firefox-family (Firefox, Zen, LibreWolf) and Chromium-family (Chrome, Brave, Edge, Arc) browsers, optionally locking their DNS to a filtering provider

The tool never asks for your password. It prints the one `sudo` command and opens the profile; you approve both. Undoing the block needs an admin password, which is the point: it's friction that outlasts an urge. New to these terms? The hosts file is a text file macOS checks before looking a name up on the internet; a configuration profile is a settings file you approve in System Settings. The [glossary](docs/learn/README.md#glossary) explains the rest. See [What each layer stops](#what-each-layer-stops) and [docs/hardening.md](docs/hardening.md) for what it doesn't stop.

## Requirements
- macOS 11 or later, and an admin password (for the profile and the one `sudo` command)
- [uv](https://docs.astral.sh/uv/) (it fetches Python 3.11+ if you don't have it). To install it, run `curl -LsSf https://astral.sh/uv/install.sh | sh` (or `brew install uv`), then open a new Terminal window.
- git, to clone this repository. If you don't have it, macOS offers to install it the first time you run `git`.

Every command below goes in Terminal (Applications > Utilities > Terminal).

## Install
```sh
git clone <repo-url>   # the HTTPS address from the Code button on the repository page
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

2. Paste this, keep the browsers you use, and save:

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
4. Run the `sudo` lines that `apply` printed, one at a time, in order, copied exactly. When asked, type your admin password; Terminal shows nothing while you type. The first time, the install step creates `/usr/local/sbin` if needed and installs the root script at `/usr/local/sbin/web-blocker-apply`; the last line writes the hosts block. If `apply` refuses to print these lines because a folder above `/usr/local/sbin` isn't root-owned (common on Intel Macs with Homebrew), see [hardening](docs/hardening.md#6-the-install-folder).
5. Approve the profile: System Settings > General > Device Management (macOS 11–12: System Preferences > Profiles), select the web-blocker profile, Install, enter your password. If no profile is waiting there, run `open ~/.local/state/web-blocker/build/web-blocker-browsers.mobileconfig` and look again.
6. Quit and reopen your browsers (they read policies at start-up).
7. Check: `web-blocker verify`. Every check line should start with `ok`, then a `N/N checks passed` total:

   ```text
   ok   hosts block present
   ok   hosts block matches plan
   ok   hosts locked: flags: schg
   …
   ok   policy landed: firefox

   7/7 checks passed
   ```

   A `FAIL` on a `hosts` line means step 4 wasn't run (or ran on an older build: run `apply` again and its new `sudo` line). A `FAIL` on `policy landed` means the profile isn't approved yet (step 5) or is from an older build. `verify` exits 1 if any check fails.

### Config reference
| Key | Values | Default |
|---|---|---|
| `[block] presets` | `adult`, `piracy`, `social`, `streaming`, `youtube` | none |
| `[block] domains` | domains, no scheme (browsers also block every subdomain) | none |
| `[block] hosts_extra` | exact extra names for the hosts file, e.g. `m.example.com` | none |
| `[block] urls` | `host/path` prefixes, browsers only, e.g. `amazon.com/gp/video` | none |
| `[allow] domains` | domains kept open, with their subdomains, even if a preset blocks them (hosts and browsers) | none |
| `[layers] hosts` | `true` / `false` | `true` |
| `[layers] firefox` | `firefox`, `zen`, `librewolf` | none |
| `[layers] chromium` | `chrome`, `brave`, `edge`, `arc` | none |
| `[dns] provider` | `cloudflare-family`, `none`, or an `https://` DoH URL (browsers only, locked) | `none` |
| `[import] stevenblack` | `porn`, `gambling`, `social`, `fakenews` (large community lists, hosts only) | none |
| `[profile] display_name` | name shown in Device Management | `web-blocker` |
| `[profile] identifier` | reverse-DNS root for the profile's identifiers; changing it installs a separate profile instead of replacing yours | `local.web-blocker` |

With `[import]` set, run `web-blocker import update` once before `apply`. It downloads lists pinned to one StevenBlack release and checks their hashes; it's the only command that uses the network. Config errors are all printed at once, one per line, and `apply` exits 2.

## What each layer stops
| Layer | Stops | Doesn't stop | Undo needs |
|---|---|---|---|
| Hosts file | the listed names (each domain, its `www.` name, preset extras) in every app, Safari included | subdomains not listed; new mirror sites; apps that use their own DNS (DNS-over-HTTPS) | admin password (`sudo`) |
| Browser profile | each domain with all its subdomains, plus URL prefixes, in the listed browsers | browsers not in the config; Safari (no policy support) | admin password (remove the profile) |
| Browser DNS (`[dns] provider`) | whole categories (e.g. adult) in the listed browsers, setting locked | Safari and other apps | admin password (remove the profile) |

Safari is covered by the hosts file only; add Screen Time's content filter for categories ([hardening](docs/hardening.md)). Nothing here covers other devices, VPNs or proxies that bypass the system resolver, or an admin who removes the block.

## Changing the block
Edit the config, run `web-blocker apply` again, approve the updated profile, and run the printed `sudo` line. Then `web-blocker verify`. Use `web-blocker apply --no-open` to regenerate the files without opening the profile.

## Rollback
`web-blocker rollback` prints the two steps and changes nothing:
1. `sudo /usr/local/sbin/web-blocker-apply remove` removes the hosts block (and leaves the file unlocked).
2. Remove the "web-blocker: browser policies" profile in System Settings > General > Device Management.

Then restart your browsers. To uninstall the tool too: `uv tool uninstall web-blocker` and `sudo rm /usr/local/sbin/web-blocker-apply`.

## With a coding agent
[docs/agents.md](docs/agents.md) shows how to hand this to Claude Code or another agent. The agent writes the config and runs the CLI; it never runs `sudo` or installs profiles.

## Hardening
An admin can undo every layer. [docs/hardening.md](docs/hardening.md) covers the steps that make undoing harder: a standard daily account, Screen Time for Safari, and the trade-offs of the hosts lock and locked DNS.

## How it works
[docs/learn/README.md](docs/learn/README.md) explains why each layer works, with labs you can run without installing anything: what happens between typing a URL and seeing a page, how the root script edits `/etc/hosts` safely, and how a configuration profile becomes a browser rule.

## Exit codes
`0` ok · `1` `verify` found a failing check · `2` usage, config or import error.

## Contributing
See [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md). Design decisions are in [docs/adr/0001-architecture-foundations.md](docs/adr/0001-architecture-foundations.md). Security reports: [SECURITY.md](SECURITY.md).

## License
[MIT](LICENSE).
