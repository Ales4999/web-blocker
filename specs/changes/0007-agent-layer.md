# 0007 agent-layer
**Why:** The charter's agent path: a user asks their coding agent (Claude Code first) to set up blocking, and the agent takes them from picking presets to the human `sudo` step without errors. The agent needs one instruction file that matches the real CLI and config, plus a page telling the user how to hand it over. Repo `AGENTS.md` stays contributor-facing.

**What:**
- `skills/web-blocker/SKILL.md` (Agent Skills format: YAML front matter `name: web-blocker` + `description`, then Markdown). The steps, in order:
  1. Check the CLI (`web-blocker --version`); if it's missing, point to the install line in docs/agents.md.
  2. Interview: presets, installed browsers (the agent may list `/Applications`), extra domains/URLs, allow-list, DNS provider, optional StevenBlack categories. Recommend a default for each.
  3. Write `~/.config/web-blocker/config.toml`; show it first and never overwrite an existing file without the user's OK.
  4. If `[import]` is set: `web-blocker import update`.
  5. `web-blocker apply`; relay the printed human steps verbatim (profile approval, `sudo` lines). The agent never runs them.
  6. After the user confirms: `web-blocker verify`, explain each `FAIL` and the next step.
  - Also: `web-blocker rollback` to undo; exit codes 0/1/2; what each layer stops and doesn't stop.
  - Hard rules: never run `sudo`, never install or remove profiles, never edit `/etc/hosts`, never touch an existing block the user didn't ask to change.
- `docs/agents.md`: what the skill does, how to install it for Claude Code (copy or symlink to `~/.claude/skills/web-blocker`), and how to use it with other agents (point them at SKILL.md). Install the CLI from a clone with `uv tool install .`.
- `tests/test_skill.py` keeps the docs true to the code.

**Out of scope:** Shipping the skill inside the wheel; a Claude Code plugin/marketplace entry; README, hardening guide and learn track (S6); the live agent-path transcript (DoD evidence, collected at step 5/6 dogfood).

**Acceptance criteria:**
- [x] SKILL.md front matter: `name` = `web-blocker`, `description` non-empty and ≤ 1024 chars
- [x] Every ```toml block in SKILL.md and docs/agents.md passes `parse_config` and `compile_plan`
- [x] Every `web-blocker <subcommand>` named in either file exists in the CLI parser
- [x] SKILL.md names every preset, Firefox-family and Chromium-family browser, DNS preset and import category the config accepts
- [x] SKILL.md states the never-`sudo` rule
- [x] No personal identifiers (PII scan clean)
- [x] Gate green

**Status:** implemented on `feat/0007-agent-layer`
