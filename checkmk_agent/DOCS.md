# Checkmk Agent

Runs the Checkmk Linux agent on this Home Assistant machine (Home Assistant OS or Supervised),
so Checkmk can monitor it: CPU, memory, disks, network, kernel - plus Home Assistant data from
the Supervisor (versions and updates, apps, backups, repairs).

## Options

| Option | Default | Meaning |
|---|---|---|
| `port` | `6556` | TCP port the agent listens on |
| `only_from` | empty | IPs or IPv4 networks (`192.168.1.0/24`) allowed to query the agent; empty = everybody |
| `encryption_secret` | empty | optional secret; if set, the output is encrypted |

## Status page

Open **Checkmk Agent** in the sidebar (or "Open Web UI" on the app page): agent state,
last queries by Checkmk, configuration, the raw agent output and the setup steps.

## Add the host in Checkmk

1. Create a host with the IP of your Home Assistant machine.
2. If you set `encryption_secret`: add a rule *Setup > Agents > Agent rules > Symmetric
   encryption (Linux, Windows)* for the host with the same secret.
3. Run the service discovery.

## Support

Maintained by Christian Wirtz ([doc@snowheaven.de](mailto:doc@snowheaven.de)). Bug reports and ideas:
[GitHub issues](https://github.com/doctore74/checkmk_homeassistant_agent/issues).

## Trademarks

Checkmk and the Checkmk logo are trademarks of Checkmk GmbH. They are used here only to show what this app works with; this app is a private project and not an official Checkmk GmbH product.
