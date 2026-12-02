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

bashio::log.info "Checkmk agent listening on TCP port ${port}."
exec socat "TCP-LISTEN:${port},reuseaddr,fork" EXEC:/usr/bin/cmk-agent-wrapper
