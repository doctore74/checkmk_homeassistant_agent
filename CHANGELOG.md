# Changelog

## [0.1.0] - 2026-12-03

First release.

### Added

- Home Assistant app **Checkmk Agent** (`amd64`, `aarch64`): runs the Checkmk Linux agent
  2.5.0p22 on the Home Assistant machine and reports the host - CPU, memory, data disk,
  disk I/O, network, kernel, uptime.
- App options `port`, `only_from` (IPs and IPv4 networks) and optional `encryption_secret`
  (symmetric encryption of the Checkmk agent).
- Agent section `homeassistant_supervisor` with data from the Supervisor API.
- MKP `homeassistant_agent` with the services **Home Assistant**, **Home Assistant Updates**,
  **Home Assistant Repairs**, **Home Assistant Backup** and **Home Assistant App &lt;name&gt;**,
  the rules *Home Assistant updates* and *Home Assistant backup*, and graphs.
- Works with Checkmk 2.4.0 and newer, every edition including Community.
