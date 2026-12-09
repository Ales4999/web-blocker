# Using web-blocker with a coding agent

`skills/web-blocker/SKILL.md` teaches an agent to set up the block for you: it interviews you, writes `~/.config/web-blocker/config.toml`, runs `web-blocker apply`, and tells you the steps that need you. It never runs `sudo` and never installs profiles; you approve the profile and run one command yourself.

This page is for people who use the tool. If you want to change the code, read [AGENTS.md](../AGENTS.md) instead.

## Install the CLI
You run this yourself, before handing over to the agent. You need [uv](https://docs.astral.sh/uv/) and git ([README requirements](../README.md#requirements)).

```sh
git clone https://github.com/al-espinosa/web-blocker.git
cd web-blocker
uv tool install .
web-blocker --version
```

## Claude Code
Make the skill available in every project by linking it into your skills folder (run from the repo root):

```sh
mkdir -p ~/.claude/skills
ln -s "$PWD/skills/web-blocker" ~/.claude/skills/web-blocker
```

Copy the folder instead of linking it if you'll delete the clone. Start a new Claude Code session and ask, for example, "block social media and YouTube on this Mac". Claude loads the skill when the request matches its description.

## Other agents
Agents without skill support can still follow the file: tell yours "read `skills/web-blocker/SKILL.md` in the folder you cloned, and follow it to set up web-blocker". The rules in it (never run `sudo`, never install profiles) hold whichever agent reads it.

## What you'll be asked to do
1. Answer one round of questions (what to block, which browsers, what to keep open).
2. Run the `sudo` lines the agent shows you, one at a time, copied exactly.
3. Approve the profile in System Settings > General > Device Management (macOS 13–14: System Settings > Privacy & Security > Profiles; macOS 11–12: System Preferences > Profiles).
4. Quit and reopen your browsers, then let the agent run `web-blocker verify`.

To undo, ask the agent for `web-blocker rollback`; it prints the two steps.
