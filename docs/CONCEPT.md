# Concept: Checkmk Agent add-on for Home Assistant

## Goal

A Home Assistant add-on that runs a Checkmk agent directly on the Home Assistant machine
(HA OS / Supervised). Checkmk gets the data from the machine itself plus Home Assistant
specific information from the Supervisor. Installing it should take minutes and make it easy
to get started with Checkmk.

Out of scope: Home Assistant entities/integrations via the HA REST API - an existing special
agent covers that already.

## Architecture

```mermaid
flowchart LR
  CMK[Checkmk server] -- "TCP 6556 (pull, optional encryption)" --> AG[Add-on: check_mk_agent<br/>Alpine, host_network]
  AG -- "/proc, /sys" --> HOST[HA OS host]
  AG -- "SUPERVISOR_TOKEN" --> SUP[Supervisor API]
```

### App (formerly "add-on")

Since Home Assistant 2026.2 add-ons are called **apps**; docs, UI texts and the repository use
that term (mentioning "add-on" once for search).

Distribution: Home Assistant 2026.11 has the built-in **Marketplace** (former HACS), but it
refuses repositories containing HA OS apps - apps are added as an **app repository** under
*Settings > Apps*. So:

- App repository (GitHub `doctore74/checkmk_homeassistant_agent`, mirrored to `checkmk1` on gitlab.thatsallmine.de) with
  `repository.yaml`, added in HA via *Settings > Apps > Repositories*; "Add repository" button
  (my.home-assistant.io redirect) in the README.
- No Marketplace entry for the app itself. A later companion integration (e.g. a status card)
  could go to the Marketplace via `hacs/default` - not part of version 1.
- Image based on `ghcr.io/home-assistant/{arch}-base` (Alpine) with the Alpine `check_mk_agent`
  (from `checkmk_alpine_agent`), version pinned in the image.
- Architectures: `amd64`, `aarch64`, `armv7`.
- No own update mechanism: updates are new add-on versions, installed through Home Assistant.
- `config.yaml` permissions (as few as possible, verified live):
  - `host_network: true` - port 6556 on the HA IP, host network counters
  - `host_pid: true` (to be verified: effect on security rating / protection mode)
  - `hassio_api: true`, `hassio_role: manager` (or lower, if sufficient)
  - `map`: `config`, `backup`, `share`, `media` read-only

### Options (add-on configuration UI)

| Option | Default | Meaning |
|---|---|---|
| `port` | `6556` | TCP port of the agent |
| `only_from` | empty (= all) | list of IPs/networks allowed to query the agent |
| `encryption_secret` | empty (= plain) | optional shared secret; if set, the output is encrypted (Checkmk rule "Encryption" / `agent_encryption` with the same secret) |

`only_from` and the encryption are enforced inside the add-on (listener wrapper), since there is
no xinetd/systemd socket on HA OS.

## Agent output

### Standard sections (from the machine)

CPU/load, memory, uptime, network interfaces, kernel counters, filesystems (as far as visible
from the container), temperatures (`/sys/class/thermal`), Raspberry Pi throttling/voltage where
available.

### Home Assistant sections (Supervisor API)

| Section | Source | Content |
|---|---|---|
| `homeassistant_os` | `/os/info`, `/host/info` | OS version, board, data disk usage |
| `homeassistant_core` | `/core/info`, `/core/stats` | version, CPU/RAM of Core |
| `homeassistant_supervisor` | `/supervisor/info` | version, health, supported |
| `homeassistant_addons` | `/addons`, `/addons/<slug>/stats` | state, CPU/RAM per add-on |
| `homeassistant_updates` | info endpoints | available updates (Core, OS, Supervisor, add-ons) |
| `homeassistant_backups` | `/backups` | age and size of the newest backup |
| `homeassistant_resolution` | `/resolution/info` | unhealthy/unsupported reasons, issues |

## MKP

Check plug-ins (`cmk.agent_based.v2`) for the sections above, rulesets for thresholds
(backup age, add-on state, update handling), graphing for CPU/RAM/disk. Built and tested
with `build_mkp.sh` on 2.4.0, 2.5.0 and the 3.0.0 daily - including the **Community
Edition**, so only APIs available there are used (no Bakery, no edition-specific features).
Also published on the Checkmk Exchange.

### Releases (installable from the GitLab group)

The MKP must be installable and auto-updatable straight from the `checkmk1` group releases:

- every GitLab release carries the asset **`<name>-<version>.mkp`** (exact naming, link to the
  package registry); prepared for an optional signature asset `<name>-<version>.mkp.sig`
- the release text is the CHANGELOG section of that version (it is shown on install/update)
- strict semantic versioning (autoupdate policies patch/minor/any), test builds as `X.Y.Z-rcN`
- the add-on and the MKP share one version number and are released together from one tag

## Getting started (for users)

1. Add the app repository and install the app, optionally set `only_from` and a secret.
2. Create the host in Checkmk (HA IP), set the same encryption secret if used.
3. Run service discovery.

The README/DOCS show screenshots of the resulting Checkmk services and link to Checkmk.

## Testing

On the real Home Assistant installation of the author, with care:

- only install/uninstall our own add-on, no changes to other add-ons, Core or OS
- start with read-only Supervisor calls, minimal permissions
- before the first install: create a full HA backup

## Open points

- Which filesystems are visible from the add-on; possibly use only `/host/info` for disk usage.
- Whether `host_pid` is needed at all (uptime/processes) and what it costs in the security rating.
- Optional Ingress status page (agent status, last query, links to Checkmk).
