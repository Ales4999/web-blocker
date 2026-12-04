# Contributing

Thanks for helping. The repo is small on purpose: the runtime uses only the Python standard library, and the only code that runs as root is one short shell script.

## Workflow

1. Fork the repo and create a branch. `main` only changes through reviewed pull requests.
2. For any behavior change, add a spec first: copy `specs/changes/0000-template.md` to `specs/changes/<id>-<slug>.md`.
3. Write a failing test, then the code.
4. Run the gate locally (below) and open a PR using the template.

## Setup

```sh
brew install uv gitleaks          # or see each tool's install docs
uv sync
git config core.hooksPath hooks   # gitleaks on commit, Conventional Commits check, no pushes to main
```

Gate (CI runs the same):

```sh
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q
```

## Rules

- **Root code.** Changes to `libexec/` (code that runs as root) need the maintainer's review and a security note in the PR: what input it reads and how that input is validated. Don't add new root-run code paths.
- **No runtime dependencies.** The package uses only the standard library. Dev tools can be proposed in an issue first.
- **No personal data.** No real UUIDs, home paths, email addresses or personal profile identifiers in code, tests or fixtures.
- **Commits** follow [Conventional Commits](https://www.conventionalcommits.org/): `type(scope): subject`, 72 characters at most. `hooks/commit-msg` checks this locally and CI checks every PR commit.
- **New browser.** A Firefox- or Chromium-family browser is one table row plus a golden test. Mark it "expected to work" until someone has run `web-blocker verify` on real hardware.

## Reporting security issues

See [SECURITY.md](SECURITY.md). Don't open public issues for vulnerabilities.
