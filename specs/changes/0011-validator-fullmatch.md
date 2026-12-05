# 0011 validator-fullmatch
**Why:** Security review (2026-12-05) found that the config validators use `re.match` with a `^…$` pattern. In Python, `$` also matches just before a trailing newline. A config string with an embedded newline, such as `"a\n.com"` (a TOML escape), passed `normalize_host` and split into extra lines in `hosts-block.txt`. The root applier rejects that file (exit 3), so nothing reached `/etc/hosts`, but `apply` built a broken file instead of reporting a config error. The same bug class affects `profile.identifier` and a custom `dns.provider` URL.

**What:**
- `plan.py`: hostname labels are checked with `fullmatch`.
- `config.py`: `profile.identifier` and the DoH URL are checked with `fullmatch`.
- Tests: an embedded newline in `block.domains`, `block.hosts_extra`, `block.urls`, `profile.identifier` and `dns.provider` is reported as a config error naming the key.

**Out of scope:** the other findings from the same review: the install folder's ownership (medium), and the applier lows (signals during the write, checking the input owner). Each gets its own spec. Leading and trailing whitespace is still stripped, as before.

**Acceptance criteria:**
- [x] The 5 new cases fail before the fix and pass after it
- [x] No `re.match` with a `$`-anchored pattern remains in `src/web_blocker/`
- [x] Gate green

**Status:** implemented on `fix/0011-hostname-newline`
