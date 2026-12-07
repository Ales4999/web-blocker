# Configuration profiles: how a generated file becomes a browser rule

Part of the learn track; read [Website blocking on macOS](website-blocking.md) first. New to hosts files, browser policy or TOML? See [Background](concepts.md). Other terms are defined in the [glossary](README.md#glossary).

## What is a configuration profile?
- **What it is:** a file (`.mobileconfig`) that hands a Mac, iPhone or iPad a bundle of settings to enforce: settings a user would normally change by hand, fixed by whoever made the profile. Each profile holds one or more *payloads*, each configuring one thing. Once approved, macOS applies it and lists it in System Settings, where you can inspect or remove it.
- **Why it exists:** organisations need hundreds of Apple devices set up the same way without touching each one. Apple introduced profiles for the iPhone and brought them to the Mac with Mac OS X Lion (2011).
- **Who manages them, and how:** usually an IT department, through an MDM server (Jamf, Kandji, Intune and others) that installs, updates and removes profiles over the network. An update is a new version with the same identifier, which replaces the old one. Individuals install profiles by hand too, for example one from a university for its Wi-Fi or one from a VPN provider.
- **What they can configure:** Wi-Fi and VPN, email and calendar accounts, certificates, passcode and disk-encryption rules, software-update timing, restrictions (camera, App Store), DNS and content filters, and any app's own preferences, which is the payload web-blocker uses. Some payloads are accepted only from MDM, such as granting apps privacy permissions.
- **Defaults:** a personal Mac has none; every installed profile was added by someone. A profile can install a certificate or route traffic through a proxy, so macOS never installs one silently: a person approves it with an admin password. Install profiles only from a source you trust, and read the payload list before you approve.
- **Why web-blocker uses one:** it's the way on macOS to give a browser enterprise policy that survives browser updates and needs an admin password to remove. [Why a profile](#why-a-profile-and-not-the-other-options) compares it with the alternatives, and [Background](concepts.md#browser-enterprise-policy) explains browser policy itself.
- **Example:** a company Mac lists several profiles in Device Management (Wi-Fi, security, its MDM enrolment). After `web-blocker apply` and approval, a personal Mac lists one: `web-blocker: browser policies`, with one payload per browser. `sudo profiles list` shows the same from Terminal.

## TL;DR
To make a browser block sites and use filtered DNS, the profile `web-blocker apply` builds answers seven questions in order:
1. **How do I hand macOS settings?** A profile file.
2. **How does macOS recognise and replace it?** The envelope.
3. **Which app is it for?** One payload per browser.
4. **Why can't I undo it as myself?** `Forced` preferences.
5. **How does the browser know to obey?** Its policy engine reads managed preferences.
6. **What does the browser enforce?** URL filters and locked DNS over HTTPS.
7. **How do I apply and check it?** Approve, restart the browser, read its policy page.

**The one idea:** it's the same mechanism companies use through MDM, installed by hand: a root-owned preferences file that outranks user settings, read by the browser as enterprise policy.

## Warm-up (predict before reading)
- The profile has a `PayloadIdentifier` and a `PayloadUUID` at the top and again in every payload. Which one decides whether re-installing *replaces* the old profile?
- What does `Forced` protect against that `defaults write` (a normal user preference) wouldn't?
- `Locked: true` and `Fallback: false` sound alike. What does each one stop?
- Why does `*://*.youtube.com/*` block `www.youtube.com`, and what has to happen for `music.youtube.com` to stay open?

## Why a profile (and not the other options)
| Option | Problem | Profile instead |
|---|---|---|
| A `policies.json` file inside the app bundle | A browser update or reinstall wipes it, and it modifies a signed app | Lives outside the app, survives updates |
| `defaults write <bundle-id> …` (user preferences) | Any process running as you can change it back, no password needed | `Forced` managed preferences win over user ones; removing them needs an admin password |
| A browser extension that blocks sites | You can disable or remove it from the browser's own settings, no password needed | Enforced from outside the browser; removal needs an admin password |
| A system-wide DNS setting | A VPN replaces the DNS server while it's connected | DoH inside the browser ignores the system and VPN DNS |

## How: the seven steps
```mermaid
flowchart LR
  C[config.toml] -- web-blocker apply --> M[web-blocker-browsers.mobileconfig]
  M -- open + approve --> P[profiles service]
  P -- writes --> MP["/Library/Managed Preferences/<br/>bundle-id.plist"]
  MP -- read at start-up --> B[browser policy engine]
  B --> F[URL filter]
  B --> D[DNS over HTTPS]
```

### 1. How do I hand macOS settings? A profile file
- **Concept:** macOS accepts managed settings in one format: a plist with the `.mobileconfig` extension. A profile is a fixed outer **envelope** holding one or more **payloads**, each configuring one thing (Wi-Fi, VPN, certificates, or any app's preferences). web-blocker builds it with Python's `plistlib`, so you never write the XML by hand. Apple: [configuration profile keys](https://developer.apple.com/documentation/devicemanagement/toplevel).
- **Example:** `web-blocker apply --no-open` writes `web-blocker-browsers.mobileconfig` to the build folder. `plutil -p web-blocker-browsers.mobileconfig` prints it readably.

### 2. How does macOS recognise and replace it? The envelope
- **Concept:** the top level says "this is a profile" and names it, so macOS can list, update and remove it:
  - `PayloadType` = `Configuration` (always, at the top level) and `PayloadVersion` = `1` (format version, always 1).
  - `PayloadScope` = whole Mac (`System`) or one user. `System` needs an admin password to install.
  - `PayloadRemovalDisallowed: true` makes removing it ask for an admin password too. Without it, a profile installed by hand can be removed without one.
  - `PayloadIdentifier`: a unique reverse-DNS name. Installing a profile with the **same identifier replaces** the old one; that's how updates work. A different identifier installs a second profile. `local.` isn't a real domain; it just means "not from a company".
  - `PayloadUUID`: a unique ID. It doesn't decide replacement. web-blocker derives it from the identifier, so the same config always builds the same file.
  - `PayloadDisplayName` / `PayloadDescription`: the text shown in System Settings → General → Device Management.
  - `PayloadContent`: the list of payloads (step 3).
- **Example:** `PayloadType: Configuration`, `PayloadVersion: 1`, `PayloadScope: System`, `PayloadRemovalDisallowed: true`, `PayloadIdentifier: local.web-blocker.browsers`, `PayloadDisplayName: web-blocker: browser policies`.

### 3. Which app is it for? The payload
- **Concept:** each payload names its kind and its target. The generic kind `com.apple.ManagedClient.preferences` ("custom app preferences") can set *any* app's preference keys. Inside it, the settings are keyed by the app's bundle ID. Each payload's own `PayloadIdentifier` only has to be unique within the profile; the convention is parent + suffix. web-blocker writes one such payload per browser you list. Apple: [profile-specific payload keys](https://developer.apple.com/documentation/devicemanagement/profile-specific-payload-keys).
- **Example:** with `firefox = ["zen"]`, the payload is `PayloadType: com.apple.ManagedClient.preferences`, `PayloadIdentifier: local.web-blocker.browsers.app.zen-browser.zen`, `PayloadContent: { "app.zen-browser.zen": … }`. You can find any app's bundle ID with `defaults read /Applications/<App>.app/Contents/Info CFBundleIdentifier`.

### 4. Why can't I undo it as myself? Forced
- **Concept:** under the bundle ID, settings are grouped by how firmly they apply. `Forced` means always enforced and re-applied; neither you nor any process running as you can override it. The alternative, `Set-Once`, only sets a default you may change, which is useless for a block. The actual keys sit in `mcx_preference_settings` inside `Forced`. macOS writes the result to a **root-owned** file, so changing or removing it needs an admin password.
- **Example:** `Forced` → `mcx_preference_settings` → the policy keys of step 6, written to `/Library/Managed Preferences/app.zen-browser.zen.plist`.

### 5. How does the browser know to obey? Its policy engine
- **Concept:** both browser families have **enterprise policies**, and on macOS both read them from managed preferences. Firefox reads them at start-up; Chromium can refresh while running, but quitting and reopening is the reliable way to apply a change.
  - **Firefox family** reads them only if the on-switch `EnterprisePoliciesEnabled` is true; the other keys are then policies. Mozilla: [policy templates](https://mozilla.github.io/policy-templates/).
  - **Chromium family** treats every managed preference as a policy; there's no switch. Google: [Chrome Enterprise policy list](https://chromeenterprise.google/policies/).
- **Example:** the Firefox payload contains `EnterprisePoliciesEnabled: true`; the Chrome payload contains `URLBlocklist` with no on-switch key (keys are stored in alphabetical order, so it isn't the first one).

### 6. What does the browser enforce? URL filters and DNS over HTTPS
- **Concept:** two kinds of policy, each closing a different gap.
  - **URL filter.** Firefox: `WebsiteFilter` with `Block` and `Exceptions` lists of [match patterns](https://developer.mozilla.org/docs/Mozilla/Add-ons/WebExtensions/Match_patterns) (`scheme://host/path`): `*://` = http or https, `*.youtube.com` = every subdomain of `youtube.com`, `/*` = any path. Chromium: [`URLBlocklist`](https://chromeenterprise.google/policies/url-blocklist/) and [`URLAllowlist`](https://chromeenterprise.google/policies/url-allowlist/), where a bare `youtube.com` covers the domain and its subdomains, and `host/path` covers a path prefix. Firefox: an exception beats a block. Chromium: the [more specific filter wins](https://support.google.com/chrome/a/answer/9942583), and on a tie the allow list wins, so allowing `youtube.com` does not reopen a blocked `youtube.com/watch`. Unlike `/etc/hosts`, wildcards and paths work, but only inside that browser.
  - **DNS over HTTPS**, only with `[dns] provider` set. Firefox: `DNSOverHTTPS` with `Enabled`, `ProviderURL`, `Locked` (the setting is greyed out, so the browser's settings can't switch providers; it protects the *configuration*) and `Fallback: false` (if the server can't be reached, don't fall back to normal unfiltered DNS; it protects the *runtime path*). Chromium: [`DnsOverHttpsMode`](https://chromeenterprise.google/policies/dns-over-https-mode/) = `secure` (DoH only, no fallback) and [`DnsOverHttpsTemplates`](https://chromeenterprise.google/policies/dns-over-https-templates/) = the provider URL. The filtering itself is the provider's, not the profile's: [Cloudflare for Families](https://developers.cloudflare.com/1.1.1.1/setup/) answers `0.0.0.0` for adult and malware domains.
- **Example:** `domains = ["example.com"]`, `allow.domains = ["music.youtube.com"]` and `provider = "cloudflare-family"` give:

  ```
  Firefox  WebsiteFilter.Block       = *://example.com/*, *://*.example.com/*, …
           WebsiteFilter.Exceptions  = *://music.youtube.com/*, *://*.music.youtube.com/*
           DNSOverHTTPS              = Enabled, ProviderURL https://family.cloudflare-dns.com/dns-query, Locked, Fallback false
  Chrome   URLBlocklist              = example.com, …
           URLAllowlist              = music.youtube.com
           DnsOverHttpsMode          = secure
           DnsOverHttpsTemplates     = https://family.cloudflare-dns.com/dns-query
  ```

### 7. How do I apply and check it? Approve, restart, read the policy page
- **Concept:** opening the `.mobileconfig` only stages it. Approving it in System Settings → General → Device Management asks for the admin password, records the profile and makes the profiles service write the managed-preferences files. The browser picks them up at its next start. Each browser has a page listing the policies it actually applied, and an unknown or misspelt key is ignored there rather than reported as fatal, so always check.
- **Example:** approve → quit the browser (⌘Q) and reopen → `about:policies` in Firefox (Active and Errors tabs) or `chrome://policy` in Chrome. `web-blocker verify` compares each browser's managed preferences with the plan and prints an `ok` line for `policy landed: zen`, or `FAIL` and the keys that differ.

## Pros and cons
| Pros | Cons |
|---|---|
| Survives browser updates and reinstalls | Covers only the browsers listed; others need their own payload |
| Managed preferences beat user ones; removal needs an admin password | An admin can still remove it in Device Management (friction, not a lock) |
| Category filtering without a hand-made list, on any network, through a VPN | Locked DoH with no fallback breaks captive portals in those browsers |
| Same skill as real MDM work (custom settings in Jamf or Intune) | Policy typos fail quietly: always check the browser's policy page |

## Alternatives
- **`policies.json` in the app bundle:** fine for Linux, Windows or portable installs; fragile on macOS.
- **An MDM server** (Jamf, Kandji, Intune): the same payloads, pushed remotely and marked non-removable. That's what companies do.
- **A `com.apple.dnsSettings.managed` payload** (system-wide encrypted DNS): covers every app, but competes with a VPN's DNS.

## Interview questions (answer first, then open)
<details><summary>1. How does a configuration profile change one app's settings on macOS?</summary>

A `com.apple.ManagedClient.preferences` payload keyed by the app's bundle ID. macOS writes the `Forced` keys into `/Library/Managed Preferences/<bundle-id>.plist`, and the app reads them through the normal preferences API, where managed values take precedence over the user's.
</details>

<details><summary>2. You re-install an edited profile and now see two in Device Management. Why?</summary>

The top-level `PayloadIdentifier` changed (in web-blocker, the `[profile] identifier` setting). Replacement is keyed on the identifier, not on the UUID or the display name.
</details>

<details><summary>3. <code>Locked</code> vs <code>Fallback: false</code>?</summary>

`Locked`: the user can't change the setting in the browser's settings. `Fallback: false`: when the chosen DoH server fails, the browser won't quietly use the system's DNS. One protects the configuration, the other the runtime path.
</details>

<details><summary>4. Why does keeping <code>music.youtube.com</code> open take an allow entry in the browser, but nothing in the hosts file?</summary>

Browser filters use wildcards (every subdomain), so an explicit exception has to override them. The hosts file matches exact names only, so a name that isn't listed is already open.
</details>

<details><summary>5. A colleague says "the profile blocks adult sites". Correct them precisely.</summary>

The profile only forces the listed browsers to use a filtering DoH provider. The provider decides what's adult and answers `0.0.0.0`. Only those browsers are affected; Safari relies on Screen Time and the hosts file, other apps on the hosts file.
</details>

## Lab (predict first, then run)
Steps 1–2 need no password. Steps 3–5 need the profile installed.

1. In a scratch folder, put this in `config.toml` and run `web-blocker apply --config config.toml --build-dir build --no-open`. Then `plutil -p build/web-blocker-browsers.mobileconfig`. Predict how many payloads there are, and find the four nesting levels (envelope → payload → bundle ID → `Forced`).

   ```toml
   schema = 1

   [layers]
   hosts = false
   firefox = ["firefox"]
   chromium = ["chrome"]

   [block]
   domains = ["example.com"]

   [allow]
   domains = ["www.example.com"]

   [dns]
   provider = "cloudflare-family"
   ```

2. Run the same command again and compare the two files with `cmp`. Predict whether they differ, and why that matters for step 2 of this page.
3. `defaults read "/Library/Managed Preferences/org.mozilla.firefox"`. Which keys do you expect, and why aren't `PayloadUUID` or `PayloadType` there?
4. Open `about:policies` (Firefox) or `chrome://policy` (Chrome), then the browser's DNS-over-HTTPS setting. What's greyed out?
5. Add a domain to your real config, run `web-blocker apply`, approve, and restart the browser. Predict: one web-blocker profile in Device Management, or two? Then check with `sudo profiles list`.
6. Compare `curl -s -H 'accept: application/dns-json' 'https://family.cloudflare-dns.com/dns-query?name=example.com&type=A'` with the same query to `cloudflare-dns.com`. Then think of a domain the family resolver should block and compare again.
