# Checkmk Agent for Home Assistant

Monitor your **Home Assistant** machine with **Checkmk**: a Home Assistant app runs the
Checkmk Linux agent directly on the machine, and an MKP adds Home Assistant specific checks.

[![Add repository to my Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fdoctore74%2Fcheckmk_homeassistant_agent)

![Services of a Home Assistant host in Checkmk](docs/screenshots/services.png)

**Status:** version 0.4.0, tested on a real Home Assistant OS installation.

## What you get

From the machine (standard Checkmk Linux agent):

- CPU load and utilization, memory, uptime, kernel counters
- data disk usage, disk I/O, network interfaces, TCP connections

From Home Assistant (Supervisor and Core API, with the MKP):

| Service | Checks |
|---|---|
| Home Assistant | Core, OS and Supervisor versions; CRIT if unhealthy or the Core API does not answer, WARN if unsupported; Core API response time |
| Home Assistant Updates | available updates for Core, OS, Supervisor and apps (state configurable) |
| Home Assistant Repairs | issues reported by the Supervisor |
| Home Assistant Backup | age of the newest backup containing the Home Assistant configuration, also automatic backups on a NAS or in the cloud; WARN if the last automatic backup failed; schedule, targets, retention |
| Home Assistant Integrations | integrations that did not load (setup error, retry, migration error) with the reason; states and ignored integrations configurable |
| Home Assistant Entities | number of entities, unavailable and unknown ones with graphs; optional levels |
| Home Assistant App &lt;name&gt; | state, version, CPU and memory of every running app |

HW/SW inventory (service *Check_MK HW/SW Inventory*): Home Assistant OS as operating system,
hardware (manufacturer, product, CPU, BIOS), a **Home Assistant** node with versions, machine,
board, boot slot, data disk, update channel, health and backup settings, plus the tables
**Apps** and **Backups**.

Host labels for rules and views: `homeassistant/installation` (`os` or `supervised`),
`homeassistant/machine` (e.g. `raspberrypi5-64`) and `homeassistant/channel`.

```mermaid
flowchart LR
  CMK["Checkmk server<br/>+ MKP homeassistant_agent"] -- "TCP 6556<br/>optionally encrypted" --> APP["Home Assistant app<br/>Checkmk Agent"]
  APP -- "/proc, /sys" --> HOST["Home Assistant OS machine"]
  APP -- "Supervisor API" --> SUP["Supervisor:<br/>Core, OS, apps, backups"]
  APP -- "Core API" --> CORE["Home Assistant Core:<br/>integrations, entities,<br/>backup settings"]
```

## Requirements

- Home Assistant **OS** or **Supervised** (apps need the Supervisor), `amd64` or `aarch64`
- Checkmk 2.4.0 or newer, any edition including **Community**

## Installation

### 1. The app in Home Assistant

1. Click the button above, or go to **Settings > Apps > App store > ⋮ > Repositories** and add
   `https://github.com/doctore74/checkmk_homeassistant_agent`.
   (The former URL `https://gitlab.thatsallmine.de/checkmk1/checkmk_homeassistant_agent` is a
   mirror of the same repository and keeps working.)
2. Install **Checkmk Agent** and set the options:

   | Option | Default | Meaning |
   |---|---|---|
   | `port` | `6556` | TCP port of the agent |
   | `only_from` | empty | IPs or IPv4 networks (`192.168.1.0/24`) allowed to query the agent; empty = everybody |
   | `encryption_secret` | empty | optional secret; if set, the agent output is encrypted |

   Recommended: set `only_from` to your Checkmk server and set an `encryption_secret`.
3. Start the app.

### 2. The MKP in Checkmk

Download `homeassistant_agent-<version>.mkp` from the
[releases](https://github.com/doctore74/checkmk_homeassistant_agent/releases) and
install it under **Setup > Extension packages** (or `mkp add` + `mkp enable` as site user).

### 3. The host in Checkmk

1. Create a host with the IP address of your Home Assistant machine.
2. If you set `encryption_secret`: rule **Setup > Agents > Agent access rules > Symmetric
   encryption (Linux, Solaris, Windows)** for this host, with the same secret.
3. Run the service discovery and activate the changes.

## Status page in Home Assistant

The app adds **Checkmk Agent** to the Home Assistant sidebar: is the agent running, when did
Checkmk last query it (and who was refused), how is it configured, what exactly does
Checkmk receive - plus the steps to add the machine in Checkmk. The page is only reachable
through Home Assistant (Ingress, admins only) and never shows the encryption secret.

![Status page](docs/screenshots/status_page.png)

## Configuration

Two rules under **Setup > Services > Service monitoring rules**:

- **Home Assistant updates**: state if updates are available (default WARN)
- **Home Assistant backup**: maximum age of the newest backup (default WARN 2 days,
  CRIT 7 days) and the state if there is no backup at all

![Rule Home Assistant backup](docs/screenshots/rule_backup.png)

## Limits

- Home Assistant Container and Core installations have no Supervisor and therefore no apps:
  install the normal Checkmk agent on the Docker host there.
- The app sees processes of its own container only; the machine values (CPU, memory, disk,
  network) are those of the host.
- The agent uses the classic transport (no agent controller / TLS registration); encryption is
  the symmetric encryption of the Checkmk agent.

## Tested with

| Component | Version | Date | Result |
|---|---|---|---|
| Home Assistant | OS 18.4, Core 2026.12.2, Supervisor 2026.12.2 (amd64) | 2026-12-13 | app 0.4.0: agent, encryption, `only_from`, Core API data (integrations, entities, backup settings incl. backups on a NAS) OK; status page, inventory and host labels OK since 0.3.0 |
| Checkmk 2.5.0 | Ultimate and Community 2.5.0p23 | 2026-12-13 | MKP build, validation and smoke test OK (0.4.0 release pipeline), rule forms checked in the GUI; checks run against the real agent output of app 0.4.0 |
| Checkmk 2.4.0 | Cloud 2.4.0p43 | 2026-12-13 | MKP build and validation OK (release pipeline) |
| Checkmk 3.0.0 | Ultimate 3.0.0-beta.1.daily.20261212 | 2026-12-13 | MKP build and validation OK (release pipeline) |

## Feedback and issues

Bug reports, ideas and pull requests are welcome on
[GitHub](https://github.com/doctore74/checkmk_homeassistant_agent/issues). Questions and
discussion: the
[Home Assistant Community thread](https://community.home-assistant.io/t/checkmk-agent-app-monitor-your-home-assistant-machine-with-checkmk/1038527).

## License

GPL-2.0-only, see [LICENSE](LICENSE). The app contains the unmodified Checkmk Linux agent
except for two marked build-time changes (shell and container detection, see
`checkmk_agent/Dockerfile`).

## Trademarks

Checkmk and the Checkmk logo are trademarks of Checkmk GmbH. They are used here only to show what this app works with; this project is a private project and not an official Checkmk GmbH product. The Checkmk logo is used only as the icon of the Home Assistant app.

## Disclaimer

I did not develop this MKP officially as an employee of Checkmk GmbH, but rather as a private individual.
