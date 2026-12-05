# 0009 learn-track
**Why:** Charter DoD includes a learn track: a stranger should be able to understand *why* each layer works, not only run it. S6b of step 4. Source: two of the maintainer's own study notes (website blocking on macOS; configuration profiles), adapted for strangers and for this tool instead of the original hand-written setup.

**What:**
- `docs/learn/README.md`: what the track is for, the order to read it, how to study (predict first; each step = a **Concept** line then an **Example** line; lab; interview questions scored with a 0–2 rubric), and a glossary of every term the pages use.
- `docs/learn/website-blocking.md`: the four questions a page load answers (browser policy, hosts, DNS, connect) and where each web-blocker layer acts; flow diagram (Mermaid); what `web-blocker apply` builds and where the files go; how the root applier edits `/etc/hosts` safely and why it's root-owned; level table (sees / covers / undo); CLI cheat sheet with the glue (`;`, `&&`, `||`, `|`, `$( )`); limits; interview questions; lab.
- `docs/learn/configuration-profiles.md`: how the generated profile works, as seven questions (profile file, envelope, payload, `Forced`, policy on-switch, what the browser enforces for Firefox and Chromium families, install and check); why a profile and not the alternatives; interview questions; lab.
- Adaptation rules: no personal identifiers, dates, networks or block lists; no Obsidian syntax (`[[links]]`, `> [!callout]`, frontmatter); GitHub Markdown and Mermaid only; every term defined in the glossary or at first use; examples use this tool's names (`local.web-blocker`, `# >>> web-blocker`, `web-blocker-apply`) and `example.com`.
- Labs run against the CLI without `sudo` where possible: `web-blocker apply --no-open --build-dir …`, `plutil -p` on the built profile, the applier's test mode (`WEB_BLOCKER_TEST_HOSTS`) on a scratch copy. Steps that read the live system are read-only and marked as needing the block installed.
- `tests/test_docs.py`: the existing checks (TOML examples, named commands, relative links) also cover every `docs/learn/*.md`; plus a check that learn pages contain no Obsidian syntax and no personal paths.

**Out of scope:** the iPhone section of the source note (parked leg L-01); Screen Time setup (already in docs/hardening.md, linked); network fundamentals beyond what the pages need (the third candidate note); translations; screenshots.

**Acceptance criteria:**
- [x] `docs/learn/` has README.md, website-blocking.md, configuration-profiles.md, linked from the main README
- [x] Every step in both pages has a **Concept** line followed by an **Example** line
- [x] Every ```toml block passes `parse_config` and `compile_plan`; every `web-blocker …` command named parses; every relative link resolves
- [x] No `[[`, `> [!`, frontmatter, `/Users/`, or the origin's paths and identifiers in docs/learn/ (test)
- [x] Facts match the code: markers, profile identifier, policy keys, applier subcommands and exit codes, build file names
- [x] Gate green

**Status:** implemented on `feat/0009-learn`
