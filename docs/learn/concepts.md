# Background: the building blocks

Read this first if any of these names is new to you. Each section answers the same questions: what it is, why it exists, where else you'll meet it, and how web-blocker uses it. The [glossary](README.md#glossary) has one-line definitions of every other term.

| Building block | In one line |
|---|---|
| [The hosts file](#the-hosts-file-etchosts) | A local list of name → address pairs the Mac checks before asking the internet |
| [Browser enterprise policy](#browser-enterprise-policy) | Settings an administrator fixes for a browser, which its user can't change |
| [Configuration profile](configuration-profiles.md#what-is-a-configuration-profile) | Apple's file for handing a Mac settings it must enforce |
| [TOML](#toml) | The plain-text format of web-blocker's config file |
| [uv](#uv) | The tool that installs web-blocker as a command |

## The hosts file (`/etc/hosts`)
- **What it is:** a plain-text file of `address name` lines. Before a program looks a name up on the internet, the operating system checks this file. A name listed there gets the listed address, and no DNS server is asked. On macOS it's `/etc/hosts` (really `/private/etc/hosts`; `/etc` is a link to it), owned by root.
- **Why it exists:** it's older than DNS. On the early internet (ARPANET, 1970s), every computer kept a copy of one shared list of all host names and their addresses, maintained by a central office. When the network grew too big for one list, DNS (1983) replaced it with a lookup spread across many servers. The local file stayed, as the first and local word on names: it works with no network, and it overrides DNS.
- **Where else you'll meet it:** every Unix-like system has one, and so does Windows (`C:\Windows\System32\drivers\etc\hosts`). Its default lines map `localhost` to the machine itself. Developers use it to point a real domain at a test server; ad and tracker blockers, including the community lists web-blocker can import, use it to send unwanted names to `0.0.0.0`.
- **Limits:** exact names only, with no wildcards (`*.example.com`) and no paths. It only affects programs that ask the system resolver, so a browser using DNS over HTTPS can go around it.
- **How web-blocker uses it:** a root script adds a marked section of `0.0.0.0 name` and `:: name` lines (names from imported lists get the `0.0.0.0` line only) and locks the file, so Safari and every other app that asks the system can't reach the blocked names. Details: [Website blocking, question 2](website-blocking.md#2-what-address-does-the-name-become-etchosts).
- **Example:** `cat /etc/hosts` on a new Mac shows a comment header and three entries: `127.0.0.1 localhost`, `255.255.255.255 broadcasthost` and `::1 localhost`. After web-blocker's `sudo` step, the file also has a section between `# >>> web-blocker` and `# <<< web-blocker`.

## Browser enterprise policy
- **What it is:** a browser setting fixed by an administrator. The browser enforces it, greys it out in its settings, and ignores the user's own choice. The browser reads policies from a place outside its own settings: on macOS, managed preferences that a [configuration profile](configuration-profiles.md#what-is-a-configuration-profile) wrote; on Windows, Group Policy; on Linux, JSON policy files (Firefox: `policies.json`).
- **Defaults:** none. On a personal computer no policy is set, so every setting is the browser's normal default and yours to change. A policy applies only once someone sets it, and then only the settings it names; everything else stays as it was.
- **Why it exists:** companies, schools and governments run thousands of computers and need every browser on them to behave the same way. Browser makers added policies to serve those customers: Chrome around 2010, Firefox in version 60 (2018).
- **What else it controls:** blocking is a small part of it. Chrome has hundreds of policies and Firefox has dozens, covering home and start-up pages, forced or banned extensions, the password manager, updates, proxies and certificates, DNS over HTTPS, developer tools, downloads and telemetry.
- **Who sets it, and when:** normally an IT department, through MDM on Macs, Group Policy on Windows, or Google's admin console for Chrome. Security and parental-control software set policies too, and so does some adware, which uses them to force a search engine or an extension. Either way the browser says so: Chrome's menu shows "Managed by your organization", and Firefox's settings say "Your browser is being managed by your organization". If you see that on a Mac nobody manages, check Device Management and the browser's policy page.
- **Why some browsers have it and others don't:** the policy engine is code each browser ships. Browsers built on Chromium (Brave, Edge, Arc and others) inherit Chrome's; browsers built on Firefox (Zen, LibreWolf) inherit Mozilla's. Each one reads policies under its own bundle ID, which is why web-blocker writes one payload per browser. Safari has no comparable URL policy; Screen Time's content filter is its closest equivalent.
- **How web-blocker uses it:** it uses the company mechanism on a personal Mac, with you as your own administrator. It sets two kinds of policy in each browser you list: a URL block list with exceptions, and, if you choose a provider, locked DNS over HTTPS. Every other setting stays at the browser's default. Details: [Configuration profiles, steps 5–6](configuration-profiles.md#5-how-does-the-browser-know-to-obey-its-policy-engine).
- **Example:** open `chrome://policy` in Chrome or `about:policies` in Firefox. Without web-blocker's profile the list is empty on most personal Macs; with it, you see `URLBlocklist` (Chrome) or `WebsiteFilter` (Firefox).

## Configuration profile
Profiles have their own page, which starts with the background: [What is a configuration profile?](configuration-profiles.md#what-is-a-configuration-profile)

## TOML
- **What it is:** a text format for configuration files: `key = value` lines, grouped under `[section]` headers, with `#` comments. The name stands for "Tom's Obvious, Minimal Language", after its author, Tom Preston-Werner; version 1.0 came out in 2021.
- **Why it exists:** a config file must be easy for people to read and write, and mean exactly one thing to programs. Older formats each miss one of those: INI has no single standard, JSON allows no comments and is strict about commas and quotes, and YAML depends on indentation and guesses types (an unquoted `no` can become "false"). TOML has comments, explicit types (text in quotes, `true`/`false`, lists in `[ ]`) and one specification.
- **Where else you'll meet it:** Python projects (`pyproject.toml`, this repository's included), Rust (`Cargo.toml`) and many command-line tools' settings. Python 3.11 and later read it with the built-in `tomllib` module.
- **How web-blocker uses it:** your whole block is one file, `~/.config/web-blocker/config.toml`. web-blocker reads it with `tomllib`, so it needs no extra package, rejects unknown keys and wrong types, and names the key in each error. Every key is listed in the [config reference](../config.md).
- **Example:** each kind of line, commented:

  ```toml
  schema = 1                   # a number: the config format version

  [block]                      # a section (TOML calls it a table)
  presets = ["youtube"]        # a list of text values
  domains = ["example.com"]

  [layers]
  hosts = true                 # a true/false value
  ```

## uv
- **What it is:** a command-line tool that installs and runs Python software. It fetches a suitable Python if needed, creates isolated environments and installs packages into them, in one tool that replaces several older ones: `pip` (install packages), `venv` (isolated environments), `pipx` (install command-line apps) and `pyenv` (manage Python versions). It's made by Astral, the company behind the Ruff linter, and first came out in 2024.
- **Why it exists:** a Python program needs a Python interpreter plus its packages at versions that work together. Installing everything into the Mac's one shared Python mixes every program's needs, and the older tools were slow and separate. uv does the isolated setup with one fast command.
- **The ideas behind it:**
  - *Package:* installable Python code with a name and a version, usually downloaded from PyPI, the public package index. web-blocker is a package; its `pyproject.toml` describes it.
  - *Virtual environment:* a private folder with its own Python and packages, so two programs never fight over versions.
  - *`PATH`:* the list of folders the shell searches when you type a command. `uv tool install` puts each app in its own environment and links its command into `~/.local/bin`, which must be on `PATH`; `uv tool update-shell` adds it.
- **Where else you'll meet it:** most new Python projects, often in place of `pip install`. Homebrew does a similar job for Mac software in general.
- **How web-blocker uses it:** `uv tool install .`, run in the cloned folder (`.` means "this folder"), installs web-blocker as a command. web-blocker uses only Python's standard library, so it has no runtime dependencies: uv downloads Python if you don't have it, and may fetch the small `uv_build` package to build web-blocker. `uv tool uninstall web-blocker` removes it. Contributors also use `uv run` to run the tests.
- **Example:** `uv tool list` shows `web-blocker` with its version and its command, and `command -v web-blocker` prints a path ending in `.local/bin/web-blocker`.
