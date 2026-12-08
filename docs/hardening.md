# Hardening

## Threat model
web-blocker is friction for a moment of urge, not a lock. Every layer needs an admin password to undo, and that delay is usually enough. It does not stop a determined admin, malware, another device, or a VPN or proxy that bypasses the system's name lookup.

### What the install checks cover, and what they can't
Between `web-blocker apply` and the `sudo` lines you paste, a program running as you could try to get its own code run as root, or to weaken the block quietly. `apply` closes the paths it can see:
- It prints the `sudo` lines only when every folder above `/usr/local/sbin/web-blocker-apply` is root-owned, not a symlink, not writable by group or others, and carries no ACL entry that grants access.
- It treats the installed applier as current only when it is one root-owned regular file with the package's exact bytes. Otherwise it prints the install lines and stops there: the line that runs the applier comes only from the next `web-blocker apply`, after it has checked the new copy, so a failed install can't leave you running the old file as root.
- It refuses to print the install lines if the package's own `web-blocker-apply` has an ACL entry that grants access, because `install` copies that ACL onto the root-owned copy. Remove it with `chmod -N` on the file it names.
- The printed lines start with `/usr/bin/sudo` and `/usr/bin/install`, so a shell alias or an earlier folder in your `PATH` can't stand in for them.
- The apply line ends with the SHA-256 of the hosts block it just built. The applier refuses a file whose hash differs, so an edit made after `apply` changes nothing.

What no printed command can defend against: a program running as you can change your shell's startup files or the installed web-blocker package itself, and then print whatever it likes. The same goes for two narrower cases:
- Between `apply` and your install line, it can add an ACL to the package's copy of the root script; `install` copies that ACL to the root-owned copy, which could let it change that copy later. The check in `apply` only sees the state at the time it runs.
- Between the first and second `apply`, it can edit your config (for example, add a site to `[allow]`); the second run then prints a valid line for the weaker block. It could edit the config before the first run just as well.

Keep the package and your config where only you change them, read each line before you paste it, and run `web-blocker verify` afterwards.
- Never run the lines with `sudo -E`: it passes your environment to root.
- When System Settings asks you to approve the profile, read its payload list. It should show only browser policies for the browsers in your config.

## 1. Use a standard account every day (the only real lock)
Optional, and best done once the block works.

If your daily account is an admin, you can remove the profile and run `sudo` whenever you like. A standard (non-admin) account can't.
1. System Settings > Users & Groups > Add User: create a second account, type **Administrator**, with a password you don't use anywhere else.
2. Log in as the new admin, then in Users & Groups turn **off** "Allow this user to administer this computer" for your daily account.
3. Set up web-blocker from the daily account. `web-blocker apply` runs as you. Approving the profile asks for an admin: enter the second account's name and password. A standard account can't use `sudo`, so for each printed `sudo` line switch to the admin in Terminal first: type `su <admin-name>` and the admin password, paste the line, then type `exit` to return to your account.
4. Make the admin password hard to reach: give it to someone you trust, or write it down and store it away from the desk.

Keep the admin password recoverable. Losing it means a macOS recovery to get admin rights back.

## 2. Safari: add Screen Time
Safari has no policy profile, so only the hosts file covers it, and only for the exact names listed. For category filtering:
1. System Settings > Screen Time > Content & Privacy: turn it on.
2. In its web content setting choose **Limit Adult Websites**, and add your own domains to the restricted list.
3. In Screen Time, turn on **Lock Screen Time Settings** with a passcode someone else holds.

## 3. The hosts lock and what it breaks
`apply` sets the system immutable flag (`schg`) on `/etc/hosts`, so nothing can edit it, not even root, until the flag is cleared. Tools that write to the hosts file (Docker Desktop, local development domains) fail while it's set. When you need one:
1. `/usr/bin/sudo /usr/local/sbin/web-blocker-apply remove`: removes the block and leaves the file unlocked.
2. Let the tool write its entry.
3. `web-blocker apply`, then run the printed `sudo` line: the block goes back and the file is locked again. Your tool's entries outside the block are kept.

`sudo /usr/local/sbin/web-blocker-apply status` shows whether the block is present and the file's flags.

## 4. Locked browser DNS: the trade-offs
With `[dns] provider` set, listed browsers send every lookup to that provider over HTTPS, and the setting is locked:
- Firefox-family browsers don't fall back to the system DNS. On a captive portal (hotel or airport Wi-Fi sign-in) or during a provider outage, pages won't load: sign in with Safari, which uses the system DNS.
- Chromium-family browsers run in secure mode with the same effect.
- Sites you listed stay blocked in these browsers regardless of DNS: the profile's URL rules act before any lookup.

## 5. What an admin can still undo
- Remove the profile (System Settings > General > Device Management (macOS 13–14: System Settings > Privacy & Security > Profiles; macOS 11–12: System Preferences > Profiles)): browser layers off after a browser restart.
- Run the applier's `remove`, or clear `schg` and edit `/etc/hosts` by hand: hosts layer off.
- Turn off Screen Time with its passcode.
- Use another browser not in the config, another device, or a VPN with its own DNS.

`web-blocker verify` shows which layers are still in place.

## 6. The install folder
The root script lives in `/usr/local/sbin`. Whoever can write that folder, or any folder above it, can replace the script and get their code run as root at your next `sudo`. `web-blocker apply` checks that every existing folder on that path is owned by root, not writable by group or others, not a symlink, and has no ACL entry that grants access; if one isn't, it still builds the files but prints no `sudo` lines for the hosts block and exits 2. It does the same if `/usr/local/sbin/web-blocker-apply` exists but isn't a regular file. `web-blocker rollback` runs the same checks and also needs the installed script to be a root-owned file only root can change; otherwise it prints only the profile step and exits 2.

The root script itself refuses to edit `/etc/hosts` (exit 4) if the file, or `/private/etc`, `/private` or `/`, has an ACL entry that grants access, or if one of those folders isn't root-owned or is writable by group or others: either would let a program running as you change what the lock then keeps. A stock Mac passes. Remove it with `/usr/bin/sudo chmod -N /etc/hosts` and run the line again.

This happens on Intel Macs where Homebrew owns `/usr/local`. Don't change Homebrew's folder owners to get past it: that breaks Homebrew. Use the browser profile layer alone, or ask in an issue so a different install folder can be supported.
