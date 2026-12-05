# Learn: how web-blocker works

The main [README](../../README.md) tells you how to run web-blocker. These pages explain **why** each layer works, so you can predict what it will and won't stop, debug it when it doesn't, and build the same thing yourself.

## Read in this order
1. [Website blocking on macOS](website-blocking.md): what happens between typing a URL and seeing a page, and where each layer of the block sits on that path. Covers `/etc/hosts`, DNS over HTTPS, browser policy, and the root script that edits the hosts file.
2. [Configuration profiles](configuration-profiles.md): how one generated file becomes a browser rule that you can't switch off without an admin password. Covers the profile format, `Forced` preferences, and the Firefox and Chromium policy keys.

Each page takes about an hour with its lab. You need a Mac and a terminal. The labs build a block into a scratch folder and never touch the live system unless a step says so, and those steps only read.

## How to study a page
The pages are built for active recall: you remember more by predicting and answering than by re-reading.

1. **Warm-up:** answer the questions at the top cold, before reading. Wrong guesses are fine; they tell you what to look for.
2. **Steps:** each step has a **Concept** line (the idea) and an **Example** line (the idea applied to something concrete). Read the Concept, try to say the Example yourself, then read it.
3. **Diagram:** after reading, redraw the flow diagram from memory.
4. **Lab:** for each step, write down what you expect, then run it. A surprise is the most useful outcome.
5. **Interview questions:** answer out loud or on paper, then open the answer. Score each one with the rubric below.

**Rubric (per question, 0–2):** 0 = wrong or vague · 1 = right idea, missing the *why* or a trade-off · 2 = correct, with a trade-off or a concrete example.

## Glossary
Every term the pages use without explaining on the spot.

| Term | Meaning |
|---|---|
| admin account | A macOS account that can use `sudo` and install profiles. A *standard* account can't. |
| bundle ID | An app's unique reverse-DNS name, e.g. `org.mozilla.firefox`. macOS uses it to find the app's preferences. |
| captive portal | The login page a café or hotel Wi-Fi shows before it lets you online. |
| CDN | Content delivery network: a company whose servers host many unrelated sites on shared IP addresses. |
| configuration profile | Apple's file format for managed settings (`.mobileconfig`), the same one companies push with MDM. |
| DNS | Domain Name System: the service that turns a name like `example.com` into an IP address. |
| DNS over HTTPS (DoH) | DNS questions sent inside encrypted HTTPS traffic to a chosen server, so the network can't see or change the answers. |
| enterprise policy | An admin-set rule a browser enforces and the user can't override in its settings. |
| hosts file | `/etc/hosts`, a plain-text list of `address name` lines that the system resolver checks before asking any DNS server. |
| IP address | A machine's numeric network address: IPv4 like `93.184.215.14`, IPv6 like `2606:2800::1`. |
| managed preferences | Settings a profile writes into a root-owned folder (`/Library/Managed Preferences/`); they win over the user's own. |
| MDM | Mobile device management: a server (Jamf, Intune, Kandji…) that pushes profiles to company Macs. |
| plist | Property list, Apple's key-value file format (XML or binary). Profiles are plists. |
| privilege escalation | Getting code to run with more rights than you have, e.g. as root. |
| resolver | The part of the operating system that turns names into addresses for every app. On macOS, the `mDNSResponder` service. |
| root | The superuser account. `sudo` runs one command as root after asking for an admin password. |
| `schg` | The "system immutable" file flag on macOS: while set, nobody can change the file, root included. |
| subdomain | A name under a domain: `music.youtube.com` is a subdomain of `youtube.com`. |
| TLS | The encryption under HTTPS. It starts after the connection is made. |
