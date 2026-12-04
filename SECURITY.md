# Security policy

web-blocker installs a script that runs as root (`web-blocker-apply`) and configuration profiles that browsers enforce. A flaw in either matters, so please report it privately.

## Reporting a vulnerability

Use GitHub's private reporting: **Security → Report a vulnerability** on this repository. Please don't open a public issue for a security problem.

Include what you found, how to reproduce it, and what an attacker could gain. You'll get an acknowledgement within 7 days.

## Scope

In scope:
- `libexec/web-blocker-apply` (root): input validation, file handling, anything that lets a non-root user run code as root or point a hostname at an address other than `0.0.0.0` or `::`.
- Generated `.mobileconfig` profiles: anything that grants more than the documented browser policies.
- The `web-blocker` CLI writing outside its build directory.

Out of scope: a user with admin rights removing their own block. web-blocker adds friction for the person who installed it. It is not a defence against an administrator of the machine (see the README's "what each layer stops" section).

## Supported versions

Only the latest release gets security fixes.
