<!-- Title = Conventional Commits header, e.g. feat(0001): add /health (CI checks it; squash merges use it as the commit message). -->

## Spec
`specs/changes/<id>-<slug>.md` · <!-- or: none (chore/deps/ci), say why -->

## Why
<!-- 1–3 lines: the problem, from the spec. -->

## What changed
- 

## Acceptance criteria (copied from the spec)
- [ ] 

## Evidence
<!-- Commands run and their result (gate from AGENTS.md); screenshots or URLs for UI/deploy changes. -->
```
<command> → <result>
```

## Risk and rollback
<!-- What could break, how to undo (revert this PR, redeploy previous). "Low: docs only" is fine. -->

## Review
- Implementer: <!-- tool/agent --> · Reviewer: <!-- tool/agent or human; ≠ implementer when independent review applies -->
- Review round: 1 / 3

## Checklist
- [ ] Gate passes locally; CI `checks` green
- [ ] Tests written first for new behavior
- [ ] No secrets, tokens or personal data; no new dependencies without the human's OK
- [ ] Docs/README/spec status updated if behavior changed
