# 0017 learn-foundations
**Why:** Plan step 6, the maintainer's study session (TRAIL D-36). The learn pages explain how each layer works, but they assume the reader already knows what the building blocks are: the hosts file, browser enterprise policy, configuration profiles, TOML and uv. The glossary gives one line each, which says *what* but not *why it exists* or *where else you meet it*. The README's config reference reads as noise in a "get running" page.

**What:**
- #1 New `docs/learn/concepts.md` ("Background"), read first. One section per building block, all with the same parts: what it is, why it exists, where else you'll meet it, how web-blocker uses it, plus one example. It covers the hosts file, browser enterprise policy (its defaults, who sets it, what else it controls, why some browsers have it and others don't, how web-blocker repurposes it), TOML and uv (with the package, virtual environment and PATH ideas behind it).
- #2 `configuration-profiles.md` opens with "What is a configuration profile?": what it is, why it exists, who manages profiles, what they can configure, what a personal Mac has by default, and why web-blocker uses one. A browser-extension row is added to "Why a profile".
- #3 Glossary stays one line per term. It gains TOML, uv and PATH; core terms link to their Background section; example IPs use the documentation ranges (RFC 5737 / RFC 3849).
- #4 README "Config reference" moves to `docs/config.md`, and Quick start links to it. While moving it, fix three claims from the README audit: `display_name` shows as `<name>: browser policies`; `import update` is the only command that downloads anything (`verify` looks names up); config errors are listed one per line (not "all at once").
- #5 Test: docs contain no private, link-local or shared-address-space IPv4 addresses (loopback `127.0.0.1` is allowed).

**Out of scope:** the other README audit findings and the security review findings (step 7, spec 0018). Changing the learn pages' step format.

**Acceptance criteria:**
- [x] `concepts.md` and `docs/config.md` are in the doc tests (links, commands, TOML examples valid, no personal paths)
- [x] Private-IP test: pattern test proves it catches 10/172.16/192.168/169.254/100.64 samples and passes loopback and documentation ranges; all docs green
- [x] Every fact about a key checked against `config.py`; no claim about a browser that the repo doesn't support beyond naming it
- [x] Gate green (221 passed)

**Status:** implemented on `docs/0017-learn-foundations`
