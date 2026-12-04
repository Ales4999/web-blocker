# web-blocker

**Status: under construction. Not ready to use yet.**

Layered website blocking for macOS, built from one TOML config:

- `/etc/hosts` (system-wide, exact names), applied by a small root script that validates its input
- Firefox-family browsers (Firefox, Zen, LibreWolf) through an enterprise policy profile
- Chromium-family browsers (Chrome, Brave, Edge) through the same profile

The design is in [docs/adr/0001-architecture-foundations.md](docs/adr/0001-architecture-foundations.md). Install steps, what each layer does and doesn't stop, rollback and hardening come with the first release.
