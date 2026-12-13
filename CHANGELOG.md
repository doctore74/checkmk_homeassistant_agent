# Changelog

## [0.4.0] - 2026-12-13

### Added

- **Home Assistant Integrations**: integrations that Home Assistant could not load, with
  domain, state and reason. Default: setup error and migration error CRIT, retry (device or
  service not reachable) WARN. New rule *Home Assistant integrations* for the states and
  integrations to ignore.
- **Home Assistant Entities**: number of entities, unavailable and unknown ones with graphs,
  unavailable ones per domain. New rule *Home Assistant entities* with optional levels.
- **Home Assistant**: checks that the Core API answers (CRIT otherwise), graph of its response
  time.
- HW/SW inventory: backup schedule, targets, retention, last and next automatic backup.

### Changed

- **Home Assistant Backup** also counts the automatic backups of Home Assistant that are stored
  only on a NAS or in the cloud. Before, only backups on the machine itself counted, so such
  setups showed far too old backups. WARN if the last automatic backup attempt failed; shows
  schedule, targets, retention and the next automatic backup.
- The app needs access to the Home Assistant Core API (`homeassistant_api`); the backup
  password is never sent to Checkmk.

## [0.3.2] - 2026-12-12

### Changed

- The app's info and documentation pages in Home Assistant name the maintainer and link to the
  GitHub issues (contact: dev@snowheaven.de).
- The Home Assistant update dialog shows the changelog.
- Project contact address dev@snowheaven.de, also as author of the MKP.

## [0.3.1] - 2026-12-12

### Changed

- GitHub (`doctore74/checkmk_homeassistant_agent`) is now the primary project: issues, pull
  requests and releases live there. gitlab.thatsallmine.de is a mirror that builds the app
  images and the MKP. The old repository URL in Home Assistant keeps working.
- The app repository shows the maintainer's e-mail address in Home Assistant.
- CI tests against Checkmk 2.5.0p23 and 2.4.0p43 and finds the 3.0 dailies under their new tag names.

## [0.3.0] - 2026-12-03

### Added

- HW/SW inventory: Home Assistant OS as operating system, hardware (manufacturer, product,
  CPU, BIOS), a **Home Assistant** node (versions, machine, board, boot slot, data disk,
  channel, time zone, boot time, health) and the tables **Apps** and **Backups**.
- Host labels `homeassistant/installation` (`os` / `supervised`), `homeassistant/machine`
  and `homeassistant/channel`.

### Changed

- Checkmk now sees Home Assistant OS instead of the app's Alpine base as the operating system
  (`cmk/os_name`, `cmk/os_version`, `cmk/os_platform`).
- The app uses the Checkmk logo as icon and logo in Home Assistant (with trademark notice).

## [0.2.0] - 2026-12-03

### Added

- Status page in Home Assistant (Ingress, entry **Checkmk Agent** in the sidebar): agent
  state, address, encryption, allowed clients, the last queries by Checkmk (answered or
  refused), the raw agent output on request, setup steps for Checkmk and links to Checkmk.
  Reachable only through Home Assistant, not from the network; never shows the secret.

### Changed

- MKP `homeassistant_agent`: no functional changes, released with the same version number
  as the app.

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
