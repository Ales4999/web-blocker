# Config reference

web-blocker reads one [TOML](learn/concepts.md#toml) file, `~/.config/web-blocker/config.toml` (or the file given with `--config`). It must start with `schema = 1`; every other key is optional. Unknown keys are errors, so a typo can't be ignored silently. The [Quick start](../README.md#quick-start) shows a complete example, and [how the keys map to each layer](learn/website-blocking.md#why-are-there-no-wildcards-in-the-hosts-file) explains why some keys are browser-only or hosts-only.

| Key | Values | Default |
|---|---|---|
| `[block] presets` | `adult`, `piracy`, `social`, `streaming`, `youtube` | none |
| `[block] domains` | domains, no scheme (browsers also block every subdomain) | none |
| `[block] hosts_extra` | exact extra names for the hosts file, e.g. `m.example.com` | none |
| `[block] urls` | `host/path` prefixes, browsers only, e.g. `amazon.com/gp/video` | none |
| `[allow] domains` | domains kept open, with their subdomains, even if a preset blocks them (hosts and browsers) | none |
| `[layers] hosts` | `true` / `false` | `true` |
| `[layers] firefox` | `firefox`, `zen`, `librewolf` | none |
| `[layers] chromium` | `chrome`, `brave`, `edge`, `arc` | none |
| `[dns] provider` | `cloudflare-family`, `none`, or an `https://` DoH URL (browsers only, locked) | `none` |
| `[import] stevenblack` | `porn`, `gambling`, `social`, `fakenews` (large community lists, hosts only) | none |
| `[profile] display_name` | name shown in Device Management, as `<name>: browser policies` | `web-blocker` |
| `[profile] identifier` | reverse-DNS root for the profile's identifiers; changing it installs a separate profile instead of replacing yours | `local.web-blocker` |

With `[import]` set, run `web-blocker import update` once before `apply`. It downloads lists pinned to one StevenBlack release and checks their hashes; it's the only command that downloads anything.

If the config has errors, `apply` lists them one per line, each naming its key, and exits 2.
