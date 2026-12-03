#!/usr/bin/with-contenv bashio
# shellcheck shell=bash
# Starts the Checkmk agent listener with the app's options.
set -e

port=$(bashio::config 'port')
mkdir -p /etc/check_mk /run/checkmk
chmod 700 /etc/check_mk /run/checkmk

# Supervisor token for the homeassistant plug-in (socat children don't get the s6 env).
umask 077
printf '%s' "${SUPERVISOR_TOKEN}" > /run/checkmk/supervisor_token

# only_from: one entry per line; empty file = everybody may connect.
: > /etc/check_mk/only_from
for entry in $(bashio::config 'only_from'); do
    echo "$entry" >> /etc/check_mk/only_from
done

if bashio::config.has_value 'encryption_secret'; then
    secret=$(bashio::config 'encryption_secret')
    secret_escaped=$(printf '%s' "$secret" | sed "s/'/'\\\\''/g")
    printf "ENCRYPTED=yes\nPASSPHRASE='%s'\n" "$secret_escaped" > /etc/check_mk/encryption.cfg
    bashio::log.info "Agent output is encrypted."
else
    rm -f /etc/check_mk/encryption.cfg
    bashio::log.warning "No encryption secret set - agent output is sent in plain text."
fi

if [ -s /etc/check_mk/only_from ]; then
    bashio::log.info "Allowed clients: $(tr '\n' ' ' < /etc/check_mk/only_from)"
else
    bashio::log.warning "only_from is empty - every client may query the agent."
fi

# The agent reads the OS from /etc/os-release; in the app that is the container's Alpine.
# Replace it with the Home Assistant system, so Checkmk shows the right OS (cmk/os_* labels).
if sup_info=$(curl -sf -H "Authorization: Bearer ${SUPERVISOR_TOKEN}" http://supervisor/info); then
    hassos=$(jq -r '.data.hassos // empty' <<<"$sup_info")
    if [ -n "$hassos" ]; then
        printf 'NAME="Home Assistant OS"\nID=haos\nVERSION_ID="%s"\nPRETTY_NAME="Home Assistant OS %s"\n' \
            "$hassos" "$hassos" > /etc/os-release
    else
        sup_os=$(jq -r '.data.operating_system // "Linux"' <<<"$sup_info")
        printf 'NAME="%s"\nID=linux\nPRETTY_NAME="%s (Home Assistant Supervised)"\n' \
            "$sup_os" "$sup_os" > /etc/os-release
    fi
fi

# Status for the Ingress page (never contains the secret).
host_ip=$(curl -sf -H "Authorization: Bearer ${SUPERVISOR_TOKEN}" http://supervisor/network/info \
    | jq -r '[.data.interfaces[] | select(.primary) | .ipv4.address[]?][0] // empty' | cut -d/ -f1) || host_ip=""
{
    echo "PORT=${port}"
    echo "ENCRYPTED=$([ -f /etc/check_mk/encryption.cfg ] && echo yes || echo no)"
    echo "ONLY_FROM='$(tr '\n' ' ' < /etc/check_mk/only_from | sed 's/ *$//')'"
    echo "HOST_IP=${host_ip}"
    echo "APP_VERSION=$(bashio::app.version)"
    echo "STARTED=$(date +%s)"
} > /run/checkmk/status.env
chmod 644 /run/checkmk/status.env
touch /run/checkmk/connections.log
chmod 755 /run/checkmk
chmod 644 /run/checkmk/connections.log
chmod 600 /run/checkmk/supervisor_token

# Ingress status page: only on the internal Supervisor network, never on the LAN.
ingress_ip=$(bashio::app.ip_address)
ingress_port=$(bashio::app.ingress_port)
httpd -f -p "${ingress_ip}:${ingress_port}" -h /var/www &
bashio::log.info "Status page on ${ingress_ip}:${ingress_port} (Ingress)."

bashio::log.info "Checkmk agent listening on TCP port ${port}."
exec socat "TCP-LISTEN:${port},reuseaddr,fork" EXEC:/usr/bin/cmk-agent-wrapper
