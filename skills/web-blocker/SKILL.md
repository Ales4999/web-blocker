---
name: web-blocker
description: Set up, check or undo layered website blocking on a Mac with the web-blocker CLI (hosts file + Firefox/Chromium policy profile + locked filtered DNS). Use when the user wants to block distracting or adult sites on macOS, change their blocklist, check that the block works, or remove it. The agent writes the config and runs the CLI; the user approves the profile and runs the one sudo command.
---

# web-blocker: set up website blocking on a Mac

You help the user build a block from one config file. You write the config and run `web-blocker`. The user does every privileged step: approving the profile and running `sudo`.

## Hard rules
- Never run `sudo`, not even when the user asks you to. Show them the line and let them run it.
- Never install or remove profiles (`profiles`, `open` on a `.mobileconfig` outside `web-blocker apply`), never edit `/etc/hosts`, never kill or reconfigure browsers.
- Never overwrite an existing config, or change a block the user already has, without their explicit OK. Show the new file first.
- Run only the `web-blocker` commands below. If one fails, stop and explain; don't work around it.

## Steps

### 1. Check the CLI
Run `web-blocker --version`. If the command isn't found, the user installs it first (docs/agents.md, "Install the CLI"), then you continue.

### 2. Interview the user
Ask in one round and recommend a default for each:

| Question | Choices | Default |
|---|---|---|
| What to block | presets `adult`, `piracy`, `social`, `streaming`, `youtube` | the ones they named |
| Extra sites | domains (blocks the domain and its subdomains in browsers), URL prefixes like `amazon.com/gp/video` (browsers only) | none |
| Keep open | allow-list domains, e.g. `music.youtube.com` | none |
| Browsers | Firefox family: `firefox`, `zen`, `librewolf` · Chromium family: `chrome`, `brave`, `edge`, `arc` | the ones installed (list `/Applications`) |
| DNS in browsers | `cloudflare-family` (filters adult sites by category, locked on), `none`, or an `https://` DoH URL | `cloudflare-family` if `adult` is picked, else `none` |
| Big community lists (hosts only) | StevenBlack categories `porn`, `gambling`, `social`, `fakenews` | none |

Safari has no policy profile: it is covered by the hosts file only. Mention Screen Time for Safari if Safari matters to them.

### 3. Write the config
Path: `~/.config/web-blocker/config.toml`. If it already exists, read it, show the diff, and ask before replacing it. Example:

```toml
schema = 1

[profile]
display_name = "web-blocker"

[dns]
provider = "cloudflare-family"

[layers]
hosts = true
firefox = ["zen"]
chromium = ["chrome"]

[block]
presets = ["adult", "social"]
domains = ["news.ycombinator.com"]
urls = ["amazon.com/gp/video"]

[allow]
domains = ["music.youtube.com"]

[import]
stevenblack = ["gambling"]
```

Leave out tables the user doesn't need. Domains have no scheme and no path; URL rules are `host/path` without a scheme.

### 4. Fetch imported lists (only if `[import]` is set)
Run `web-blocker import update`. It downloads the pinned StevenBlack files and checks their hashes. It's the only command that downloads anything. A hash mismatch writes nothing and exits 2: report it, don't retry with other sources.

### 5. Build the block
Run `web-blocker apply`. It writes the generated files to its build folder, opens the profile so System Settings shows it, and prints the human steps. Relay those steps to the user exactly as printed:
1. If shown, the two `/usr/bin/sudo /usr/bin/install …` lines that create `/usr/local/sbin` and install the root applier. That run prints no apply line: once the user has run them, run `web-blocker apply` again, which checks the installed copy and then prints the line below.
2. `/usr/bin/sudo /usr/local/sbin/web-blocker-apply apply <file> <sha256>` to write the hosts block. The hash binds the line to the file `apply` just built: if the applier reports a checksum mismatch, run `web-blocker apply` again and relay the new line; never edit the hash.
3. Approve the profile in System Settings > General > Device Management (macOS 13–14: System Settings > Privacy & Security > Profiles; macOS 11–12: System Preferences > Profiles).

Then wait until the user says they're done, and ask them to quit and reopen the listed browsers before you run `verify`. Use `web-blocker apply --no-open` when they only want to regenerate files. If `apply` exits 2 saying a folder is not owned by root, relay that message and point to docs/hardening.md; don't suggest changing folder owners yourself.

### 6. Verify
Run `web-blocker verify`. Each line is `ok` or `FAIL` with a detail; the last line counts the passes. For each `FAIL`, say which step it points to:
- `hosts block` / `hosts locked` checks fail → the `sudo … apply` step wasn't run, or ran on an older build: run `web-blocker apply` again and have the user rerun the printed `sudo` line.
- `policy landed` checks fail → the profile isn't approved yet, or it's from an older build: the user approves the newest one in Device Management.
Policies reach a browser on its next start; ask the user to quit and reopen it, then test a blocked site.

## Undo
Run `web-blocker rollback`. It changes nothing; it prints the two steps the user runs: the `sudo … remove` line and removing the profile in Device Management. If it exits 2 it printed only the profile step: relay its message (the root script or its folder can't be trusted, see docs/hardening.md section 6); never write the `sudo` line yourself.

## Exit codes
`0` ok · `1` `verify` found a failing check · `2` usage, config or import error (every error is printed on its own line; fix the config and rerun).

## What each layer stops and doesn't
- **Hosts file** (all apps, Safari included): blocks the listed names exactly (each domain plus its `www.` name and preset extras). Subdomains not listed stay open. A browser with its own DNS-over-HTTPS can skip it, which is why the browser layer exists.
- **Browser policy profile** (listed browsers only): blocks each domain with all its subdomains, plus URL prefixes; locks the browser's DNS setting when a provider is set. Browsers not in the config are not covered.
- **Not covered:** other devices, browsers not in the config, VPNs or proxies that bypass both, and an admin user who removes the profile or the hosts block. The block adds friction; it isn't a lock against the Mac's own admin.
