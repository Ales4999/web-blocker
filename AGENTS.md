# AGENTS.md: rules for every agent in this repo (Claude Code, Codex, Devin)
Purpose: layered website blocking for macOS (hosts + browser policy profiles) from one TOML config; design in docs/adr/0001. Data class: public (no personal data).
Gate (run before every commit): `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q` (+ hooks/pre-commit = gitleaks on staged files).

## Loop (dev-system runbook: roles, D-36, D-39, D-44)
1. Work starts from a spec: `specs/changes/<id>-<slug>.md` (Why, What, Out of scope, Acceptance criteria, Status). Identifiers use letters, digits and `-` only.
2. Roles: planner (docs, specs) · implementer · reviewer (read-only) · verifier. Any agent can fill any role. Work on a branch in a worktree. Give concurrent editors separate worktrees and assign one integration lead per task.
3. Test first: a failing test, then the code. No new dependencies without the human's OK.
4. Small diff, one spec per branch. Commit messages follow Conventional Commits (`type(scope): subject`, ≤ 72 chars; types: build, chore, ci, docs, feat, fix, perf, refactor, revert, style, test); scope = spec id when there is one, e.g. `feat(0001): add /health`. hooks/commit-msg checks locally, CI checks every PR commit.
5. The lead verifies against the spec. If independent review is selected or required by the repo, assign a separate read-only reviewer. Either tool can review.
6. At most 3 review rounds, then the human triages what's left (fix, accept as known, new spec). Spec gaps go back to the human; don't patch around the spec in code.
7. When handing off, the lead records the worktree, branch, pending edits, last check and next action in `HANDOFF.md`. The incoming tool resumes from that record.
8. Agents may push their branch and open a PR with test evidence; reviewers post findings as a PR review. Only the human merges into `main`: never run `gh pr merge`, never push to `main`/`master` (hooks/pre-push blocks it), never bypass hooks with `--no-verify`.
9. CI runner outage: if the required `macos` check ends *cancelled* with "not acquired by Runner of type hosted" (GitHub's macOS capacity, not a test failure), rerun it first. If it keeps failing and the same commit passed `macos` on its push run, the human may merge with `gh pr merge <n> --squash --admin`: ruleset protect-main lets the repo admin role bypass on pull requests only. Agents never use the bypass; they report the stall and hand off.

## Don't
Never run `sudo`, install profiles, or touch `/etc/hosts` or the live block: those are human steps (ADR-0001 D3). Runtime stays stdlib-only. Changes under `libexec/` (root-run) need a security note in the PR and the human's review.
No secrets, tokens or personal data in code, tests, prompts or commits. Don't edit AGENTS.md or specs you weren't asked to change.
