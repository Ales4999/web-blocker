# 0016 guide-clarity
**Why:** Plan step 6b. A fresh-eyes agent with no project context followed README, agents.md, hardening, the learn pages and SKILL.md as two personas: a non-developer Mac user and a coding agent. It found 15 items (2 blockers). Verdict: the non-developer couldn't get past install without help: no clone command, no way to install uv, no word on where to type commands.

**What:**
- #1 README and agents.md: `git clone <repo-url>` (a placeholder; no owner handle in docs) + `cd web-blocker` before `uv tool install .`.
- #2 Requirements: a uv install command, git via the macOS prompt, and "commands go in Terminal".
- #3 Quick start order matches `apply`'s printed order: `sudo` lines (step 4), then the profile (step 5). agents.md "what you'll be asked" uses the same order. This also restores the macOS 11–12 path from #17, which was lost in the merge.
- #4 If no profile is waiting in Device Management: an `open <build>/web-blocker-browsers.mobileconfig` fallback.
- #5 `sudo` lines: one at a time, in order; the password doesn't echo.
- #6 `verify`: sample output, and which step a FAIL points to.
- #7 Intro: one-sentence glosses of the hosts file and profiles, plus a glossary link.
- #9 agents.md: the human runs the install; agents are told which folder SKILL.md is in.
- #10 SKILL.md step 5: ask the user to restart their browsers before running `verify`.
- #11 hardening §1: optional, done once the block works; spelled-out `su` / `exit` steps.
- #12 Install: what success and "not found" look like.

**Out of scope:** #8 (uninstall order is already right: "Then"); #13 (an issue link, once the repo is public); #14 (the learn lab is optional and has a fallback); #15 (SECURITY.md is read on GitHub, where "this repository" is clear). Step 6a (a verbatim run on a fresh account) needs the maintainer.

**Acceptance criteria:**
- [x] Each item above changed; printed step order checked against `cli.py` `cmd_apply`; sample check names checked against `layers/hosts.py` and `layers/browsers.py`
- [x] Gate green (test_docs: links, commands, TOML)

**Status:** implemented on `docs/step6-guide-clarity`
