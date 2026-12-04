# 0001 skeleton
**Why:** Every later slice needs a package, a gate and CI to land in; the public-repo security baseline must exist before any feature code.
**What:** uv project `web-blocker` (src layout, stdlib-only runtime), CLI `--version`, `identifiers.py` with the fixed `WEB_BLOCKER_NS` (ADR-0001 D4), tests, gate (ruff lint + format, mypy strict, pytest), CI (`checks` on Ubuntu, `macos` with plutil lint, weekly/manual full-history gitleaks), Dependabot (actions + uv), SECURITY.md, CONTRIBUTING.md, CODEOWNERS, PR template, ADR-0001.
**Out of scope:** config, presets, layers, probe, root applier (slices S1–S4); GitHub repo settings (applied by the maintainer after the repo exists).
**Acceptance criteria:**
- [ ] `uv run web-blocker --version` prints `web-blocker 0.1.0.dev0`
- [ ] Gate passes locally; `gitleaks git` finds nothing
- [ ] CI `checks` and `macos` green on the PR
- [ ] No personal identifiers in tracked files
**Status:** open
