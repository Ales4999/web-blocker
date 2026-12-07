# Website blocking on macOS: hosts, DNS over HTTPS and browser policy

After this page you should be able to say, for each file web-blocker builds, at which point of a page load it acts, what it depends on, and how to write a minimal version yourself. New to hosts files, browser policy or TOML? Start with [Background](concepts.md). Other terms are defined in the [glossary](README.md#glossary).

## TL;DR
A page load answers four questions in order, and web-blocker can block at the first three:
1. **Does the browser allow this URL?** A browser with an enterprise policy checks it first. web-blocker's [profile](configuration-profiles.md) sets that policy for Firefox-family and Chromium-family browsers.
2. **What address does the name become?** The Mac's resolver checks `/etc/hosts` before any DNS server. web-blocker's root script writes blocked names there as `0.0.0.0`, an address with no website behind it.
3. **Which DNS server answers everything else?** With `[dns] provider` set, the listed browsers ask a filtering DNS server over HTTPS, which answers `0.0.0.0` for whole categories. Other apps ask whatever server the network hands out.
4. **Can it connect?** For a blocked name, no: the browser shows "can't connect".

**The one idea:** a block stops only the software that passes through the layer it lives in, so you pick a layer by *who* you need to stop. Every layer needs an admin password to undo: it's friction that outlasts an urge, not a lock against an admin.

## Warm-up (predict before reading)
- `youtube.com` is blocked by both the profile and the hosts file. In Firefox, which one stops it first, and why is the other still worth having?
- Why can `music.youtube.com` stay open in the browser with one `[allow]` line, while the hosts file needs no line at all?
- Safari has no policy support. What blocks `youtube.com` in Safari?
- `dig www.youtube.com` shows a real address, yet Safari can't open the site. Why?

## The flow: from typing a URL to the blocked page
```mermaid
flowchart TD
  A["You type youtube.com, press Enter"] --> B{"Browser has a web-blocker policy?"}
  B -- yes --> P{"1 URL matches a Block pattern and no Exception?"}
  P -- yes --> PB["Browser's 'blocked by your organization' page (nothing sent)"]
  P -- no --> H
  B -- "no (e.g. Safari)" --> H{"2 Name listed in /etc/hosts?"}
  H -- yes --> X["4 Connect to 0.0.0.0 fails: 'can't connect'"]
  H -- no --> D{"3 DNS: policy browsers ask the DoH provider; others ask the network's DNS"}
  D -- "blocked category (DoH provider only)" --> X
  D -- real address --> OK["4 Connect + TLS, page loads"]
```

## The four questions
### 1. Does the browser allow this URL?
- **Concept:** this check runs inside the browser, before any network traffic, and each browser family has its own policy engine. Both read enterprise policies at start-up from managed preferences that a configuration profile put there.
  - **Firefox family** (Firefox, Zen, LibreWolf) tests each URL against `WebsiteFilter` match patterns. A match in `Exceptions` wins over a match in `Block`.
  - **Chromium family** (Chrome, Brave, Edge, Arc) tests it against `URLBlocklist` and `URLAllowlist`. The more specific rule wins; on a tie, the allow list wins.
  - **Safari** has no such policy; macOS's Screen Time content filter is its equivalent ([hardening](../hardening.md)).
- **Example:** with `domains = ["example.com"]`, Firefox gets the patterns `*://example.com/*` and `*://*.example.com/*`, so `https://www.example.com/page` shows the blocked page and no request leaves the Mac.

### 2. What address does the name become? (`/etc/hosts`)
- **Concept:** before connecting, a program must turn the name into an IP address. On macOS it asks the system resolver (`getaddrinfo()`, served by the `mDNSResponder` service).
  - The resolver reads `/etc/hosts` **before** asking any DNS server, so a line `0.0.0.0 www.example.com` wins.
  - Safari and almost every other app use this resolver, so the hosts file covers them.
  - Browsers using DNS over HTTPS skip the system resolver, except that Firefox never sends names listed in `/etc/hosts` over DoH: it resolves them through the system, which returns the hosts entry ([Mozilla DoH docs](https://firefox-source-docs.mozilla.org/networking/dns/dns-over-https-trr.html)).
- **Example:** with the block installed, `dscacheutil -q host -a name www.example.com` (which asks the system resolver) prints `ip_address: 0.0.0.0`, while `dig +short www.example.com` (which asks a DNS server directly) prints the real address.

### 3. Which DNS server answers everything else?
- **Concept:** a name that isn't in the hosts file goes to a DNS server.
  - With `[dns] provider` set, the listed browsers use DNS over HTTPS to that server, so the Wi-Fi network and a VPN can't see or change the answer. The setting is locked, and fallback to normal DNS is off.
  - A filtering provider such as Cloudflare for Families answers `0.0.0.0` for adult and malware domains on purpose. That catches sites that are on no list.
  - Safari and other apps ask whatever server the network hands out (`scutil --dns` shows it), so they get no category filter from this step.
- **Example:** with `provider = "cloudflare-family"`, an adult site you never listed still fails to load in the listed browsers, because the provider answered `0.0.0.0`. In Safari it loads unless Screen Time's adult filter is on.

### 4. Why does `0.0.0.0` end in "can't connect"?
- **Concept:** `0.0.0.0` (and `::` for IPv6) means "no particular address", and macOS treats a connection to it as a connection to *this* Mac. Nothing listens on the web ports (80 and 443), so the connection is refused in milliseconds. The block needs both an IPv4 and an IPv6 line, because sites have both kinds of address and the browser would use whichever one isn't blocked.
- **Example:** `curl -sS -m 5 https://www.example.com` with the block installed fails with `Failed to connect … after 2 ms` or similar. If you run a local web server on port 443, it receives these requests instead (harmless, but surprising).

## What `web-blocker apply` builds
- **Concept:** `apply` reads your config, expands presets, and writes two files to a build folder. It never runs `sudo` and never edits the system: it prints the commands you run.
  - `hosts-block.txt`: the lines for the hosts file, two per name (`0.0.0.0` and `::`), except names from `[import]`, which get only the `0.0.0.0` line, as the StevenBlack lists ship them, so those names may still be reachable over IPv6. Each domain also gets its `www.` name; `hosts_extra` adds exact names.
  - `web-blocker-browsers.mobileconfig`: one profile with a payload per browser you listed.
  - `web-blocker verify` then checks that what's installed matches what was built.
- **Example:** a config with `presets = ["youtube"]`, `domains = ["example.com"]` builds a `hosts-block.txt` of 22 lines (11 names × 2). `music.youtube.com` isn't among them, so it stays open without any allow rule.

```
your config.toml ──web-blocker apply──▶ build/hosts-block.txt ──sudo web-blocker-apply apply <file> <hash>──▶ /etc/hosts (locked: schg)
                                    │                                                         /etc/hosts.before-web-blocker (first-run backup)
                                    └──▶ build/web-blocker-browsers.mobileconfig ──open + approve──▶ profiles service
                                                                                   └──writes──▶ /Library/Managed Preferences/<bundle-id>.plist
```

| Path | Role | Owner |
|---|---|---|
| `~/.config/web-blocker/config.toml` | Your config: the only file you edit | you |
| `~/.local/state/web-blocker/build/` | What `apply` builds. Regenerate it, never edit it | you |
| `/usr/local/sbin/web-blocker-apply` | The root script `sudo` runs, a copy of the one in the package | root, mode 755 |
| `/etc/hosts` | The live name block, between `# >>> web-blocker` and `# <<< web-blocker` | root, locked `schg` |
| `/etc/hosts.before-web-blocker` | The hosts file as it was before the first run | root |
| `/Library/Managed Preferences/<bundle-id>.plist` | What the installed profile produced, one per browser | root |

**How the layers overlap:** a domain in the config lands in both the profile and the hosts file. In a policy browser the profile stops it at step 1; the hosts file is the backstop for Safari and every other app.

## The root script: how it edits `/etc/hosts` safely
### What must it achieve?
- **Concept:** put the built lines into `/etc/hosts` between the markers. Re-running must replace the old block, not add a second one. A failure must not leave a half-written file, and the file must stay locked between runs.
- **Example:** `web-blocker-apply apply hosts-block.txt <sha256>` checks the file against the hash `web-blocker apply` printed, then deletes the old `# >>> web-blocker … # <<< web-blocker` section, appends the new one and prints `block: applied (22 entries)`.

### Why root, and why a separate copy?
- **Concept:** editing `/etc/hosts` needs root. If root ran a file *you* can edit, any program running as you could change it and get its code run as root at your next `sudo`: privilege escalation. So:
  - `sudo` runs only the root-owned copy in `/usr/local/sbin`, installed with `install -o root -g wheel -m 755`. Every folder above it must be root-owned too, or a program running as you could swap the file; `apply` checks this before printing the `sudo` lines.
  - The script reads **data**, never code: every input line must match `0.0.0.0 name` or `:: name` with a plain hostname, or it refuses.
  - It copies the input first and validates the copy, so the file can't change between the check and the write.
- **Example:** an input line `0.0.0.0 example.com; rm -rf /` fails the line check, and the script prints `input has 1 invalid line(s); nothing changed` and exits 3.

### How does it edit safely?
- **Concept:**
  - `set -euo pipefail`: stop at the first error, so a broken run fails loudly instead of half-applying.
  - It refuses to run if the hosts file is a link, isn't owned by `root:wheel`, or is writable by others.
  - It checks there's zero or one marker pair, in order. A start marker without an end would otherwise delete everything after it.
  - It builds the whole new file in a temporary file next to `/etc/hosts`, then swaps it in with one `mv` (a rename: anything reading the file sees the old one or the new one, never half), then locks it with `chflags schg`. Interrupt signals (Ctrl-C) are ignored during the swap.
- **Example:** with a stray `# >>> web-blocker` line and no end marker, the script prints `unbalanced or duplicate web-blocker markers in /etc/hosts; fix by hand`, exits 4 and changes nothing.

### How does the change take effect?
- **Concept:** macOS caches recent answers, so an old real address keeps working until the cache expires. The script empties the cache and tells `mDNSResponder` to reload. Firefox reads policies at start-up; Chromium browsers may pick changes up while running, but not reliably, so quit and reopen every browser.
- **Example:** after the write the script runs `dscacheutil -flushcache` and `killall -HUP mDNSResponder`. Then `web-blocker verify` resolves a few blocked names and expects `0.0.0.0`.

### Why are there no wildcards in the hosts file?
- **Concept:** the hosts file matches **exact names only**, with no wildcards and no paths. Anything not listed passes. That's why the hosts file stops fewer things than the browser policy, and why some keys are browser-only.
  - `domains` → the domain and `www.` + the domain in hosts; the domain and all its subdomains in browsers.
  - `hosts_extra` → exact extra names, hosts only (e.g. `m.youtube.com`).
  - `urls` → host-plus-path prefixes, browsers only.
- **Example:** `urls = ["example.org/videos"]` blocks `example.org/videos/…` in browsers, but `example.org` itself stays reachable everywhere, because hosts can't see paths.

## At what level does each layer work?
**Level** = how far along the page load the block acts. The earlier it acts, the more it knows about the request, but the fewer programs it covers.

| Layer | Level | Sees | Covers | Wildcards / paths | Undo needs |
|---|---|---|---|---|---|
| Browser policy | Inside the browser, before any traffic | full URL | listed browsers | yes / yes | admin (remove the profile) |
| `/etc/hosts` | The OS's name lookup, before any DNS server | host name | every app using the system resolver | no / no | `sudo` |
| DoH provider | A remote DNS server | host name, by category | listed browsers | categories | admin (remove the profile) |
| *Not used:* firewall (`pf`) | Network packets, by IP address | IP and port | everything | no / no | `sudo` |

The firewall isn't used because CDNs put thousands of sites on shared IP addresses that change often: an IP rule would block unrelated sites and miss the target after the next change.

## CLI cheat sheet
### Each command on its own
| Command | What it does | Used for |
|---|---|---|
| `sudo <cmd>` | Run one command as root (asks for your password) | The applier and nothing else |
| `id -u` | Print your user number (root = 0) | "Am I root?" |
| `install -o root -g wheel -m 755 SRC DST` | Copy and set owner, group and permissions in one step | Install the root script |
| `stat -f '%Su:%Sg' FILE` | Print owner and group | The script's safety check |
| `ls -lO FILE` | Long listing **with** file flags (capital O, macOS only) | Is the hosts file `schg`? |
| `chflags schg FILE` / `chflags noschg FILE` | Set / clear "system immutable" | Lock / unlock the hosts file |
| `grep -c PATTERN FILE` | Count matching lines (`^` = start of line) | Count entries |
| `sed -n '/A/,/B/p' FILE` | Print only the lines from a match of A through a match of B | Show the installed block |
| `dscacheutil -q host -a name H` | Ask the **system** resolver (reads hosts) | "What does the Mac think this is?" |
| `dig +short H` | Ask a DNS **server** directly (skips hosts) | "What's the real address?" |
| `dscacheutil -flushcache` | Empty the lookup cache | After editing hosts |
| `killall -HUP mDNSResponder` | Tell the resolver service to reload | After editing hosts |
| `scutil --dns` | Show which DNS servers the Mac uses now | Router vs VPN DNS |
| `curl -sS -m 5 URL` | Fetch a URL from the terminal (`-m` = timeout in seconds) | Prove the block without a browser |
| `plutil -p FILE` | Print a plist readably | Read the built profile |
| `sudo profiles list` | List installed configuration profiles | Is the web-blocker profile there? |

### How they join (the glue)
| Glue | Meaning | Example |
|---|---|---|
| `a; b` | Run a, then b, whatever happens | `dscacheutil -flushcache; killall -HUP mDNSResponder` |
| `a && b` | Run b only if a succeeded | `plutil -lint FILE && open FILE` |
| `a \|\| b` | Run b only if a failed | `grep -c x FILE \|\| true`: a count of 0 isn't fatal |
| `a \| b` | a's output becomes b's input | `ls -lO /etc/hosts \| grep -q schg` |
| `$(a)` | Paste a's output into the command | `[ "$(id -u)" -eq 0 ]` |
| `set -euo pipefail` | `-e` stop on error · `-u` unset variable = error · `pipefail` a failing pipe step fails the pipe | First line of the root script |

### Composed commands, decoded
- **Count the installed entries:** `sed -n '/^# >>> web-blocker/,/^# <<< web-blocker/p' /etc/hosts | grep -c '^0\.0\.0\.0'`. Print only the block → count the IPv4 lines.
- **Is it locked?** `ls -lO /etc/hosts | grep -q schg && echo locked`. List with flags → silent search → print only on a match.
- **First address for a name:** `dscacheutil -q host -a name www.example.com | awk '/ip_address/{print $2; exit}'`. Ask the resolver → keep the second word of the first `ip_address` line.

## Write your own (minimal version)
The hosts block in five lines, without the root script's safety rails. Run it only on a Mac without web-blocker installed, or use your own markers as here:

```bash
#!/bin/bash
set -euo pipefail
sudo sed -i '' '/# >>> my-block/,/# <<< my-block/d' /etc/hosts
printf '# >>> my-block\n0.0.0.0 example.com\n:: example.com\n# <<< my-block\n' | sudo tee -a /etc/hosts >/dev/null
sudo dscacheutil -flushcache; sudo killall -HUP mDNSResponder
```

`tee -a` appends as root. `sudo printf … >> /etc/hosts` would fail, because the `>>` is done by your own shell, which isn't root. If web-blocker has locked the file, this fails on the first `sed`: the lock is doing its job.

## Limits
- The hosts file matches exact names: new mirror sites and unlisted subdomains get through.
- Safari gets no category filter from DNS; Screen Time's adult filter covers it ([hardening](../hardening.md)).
- Locked DoH with no fallback breaks captive portals and fails during a provider outage in the listed browsers. Use Safari for those.
- The `schg` lock also stops tools that write to the hosts file (Docker, local development domains) until you remove the block.
- An admin can undo every layer. A standard (non-admin) daily account is the only real lock.

## Interview questions (answer first, then open)
<details><summary>1. Why does a hosts entry beat the DNS server, and why doesn't <code>dig</code> show it?</summary>

The system resolver checks `/etc/hosts` before any server. `dig` is a DNS client that talks to a server directly, so it skips the hosts file. Use `dscacheutil -q host` to see what apps see.
</details>

<details><summary>2. A Firefox-family browser uses DNS over HTTPS only. How can <code>/etc/hosts</code> still affect it?</summary>

Names listed in the hosts file are excluded from DoH and resolved through the system resolver, which returns the hosts entry ([Mozilla DoH docs](https://firefox-source-docs.mozilla.org/networking/dns/dns-over-https-trr.html)).
</details>

<details><summary>3. Why both <code>0.0.0.0</code> and <code>::</code> lines?</summary>

Sites have IPv4 and IPv6 addresses and the client may use either. Blocking one leaves the other open.
</details>

<details><summary>4. Why does <code>sudo</code> run a copy in <code>/usr/local/sbin</code> instead of the script in the package?</summary>

Anything running as you can edit files you own. Running such a file as root would hand that code root (privilege escalation). Root runs only a root-owned copy that others can't write, and the copy reads only validated data.
</details>

<details><summary>5. You want to block a site but keep one of its subdomains open. How does each layer do it?</summary>

Browser policy: Block covers the domain and every subdomain; an `[allow]` entry becomes an Exception (Firefox) or allow-list entry (Chromium), which wins. Hosts: it lists only the domain and its `www.` name, so the subdomain is open simply because it isn't listed. (An allowed domain also drops itself and its subdomains from the hosts block, if a preset listed them.)
</details>

<details><summary>6. Why not a firewall rule by IP address?</summary>

CDNs put many sites on shared IP addresses that change often: you'd block unrelated sites and miss the target after the next change. Names and URLs are the stable handle.
</details>

## Lab (predict first, then run)
Steps 1–4 run in a scratch folder and need no password. Steps 5–6 only read the live system and need the block installed.

1. **Build without installing.** Make a scratch folder, put this in `config.toml` there, then run `web-blocker apply --config config.toml --build-dir build --no-open`. Before you open `build/hosts-block.txt`, predict its number of lines, and whether `example.org` appears.

   ```toml
   schema = 1

   [layers]
   hosts = true
   firefox = ["firefox"]

   [block]
   presets = ["youtube"]
   domains = ["example.com"]
   urls = ["example.org/videos"]

   [allow]
   domains = ["music.youtube.com"]
   ```

2. **Run the root script on a fake hosts file.** The script has a test mode: run as yourself with `WEB_BLOCKER_TEST_HOSTS` set, it edits that file instead of `/etc/hosts`. From the scratch folder, with `APPLIER` set to the script's path: the one after `/usr/bin/install -o root -g wheel -m 755` in step 1's output, or `/usr/local/sbin/web-blocker-apply` if you've already installed it (`apply` prints the install line only when the copy is missing or outdated):

   ```sh
   printf '127.0.0.1 localhost\n' > hosts
   HASH=$(shasum -a 256 build/hosts-block.txt | cut -d' ' -f1)
   WEB_BLOCKER_TEST_HOSTS="$PWD/hosts" bash "$APPLIER" apply build/hosts-block.txt "$HASH"
   WEB_BLOCKER_TEST_HOSTS="$PWD/hosts" bash "$APPLIER" apply build/hosts-block.txt "$HASH"
   ```

   Predict: after the second run, how many `# >>> web-blocker` lines are in `hosts`? Which new file appeared next to it, and what's in it?
3. **Break it on purpose.** Append a lone `# >>> web-blocker` line to the fake `hosts` and run `status` the same way. Predict the message and the exit code (`echo $?`).
4. **Feed it bad data.** Add the line `0.0.0.0 example.com; echo hi` to a copy of `hosts-block.txt` and `apply` it the same way, with the copy's own hash (the old one would fail the checksum first). Predict what happens to the fake `hosts`.
5. **Two resolvers.** With the block installed: `dig +short www.youtube.com` vs `dscacheutil -q host -a name www.youtube.com`. Predict both.
6. **Path vs name.** With `urls = ["amazon.com/gp/video"]` in your real config and a policy browser listed, open `amazon.com` and then `amazon.com/gp/video/storefront`. Which layer stops the second one, and why couldn't hosts do it?
7. Draw the flow diagram from memory, numbering the four questions.
