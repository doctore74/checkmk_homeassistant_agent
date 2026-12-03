#!/bin/bash
# Status page of the Checkmk Agent app, shown through Home Assistant Ingress.
# Only the Supervisor's Ingress proxy may call it; it never shows the encryption secret.

if [ "${REMOTE_ADDR}" != "172.30.32.2" ]; then
    printf 'Status: 403 Forbidden\r\nContent-Type: text/plain\r\n\r\nForbidden\n'
    exit 0
fi

STATUS=/run/checkmk/status.env
LOG=/run/checkmk/connections.log
PORT="?"; ENCRYPTED="?"; ONLY_FROM=""; HOST_IP=""; APP_VERSION="?"; STARTED=""
# shellcheck disable=SC1090
[ -r "$STATUS" ] && . "$STATUS"

esc() { sed -e 's/&/\&amp;/g' -e 's/</\&lt;/g' -e 's/>/\&gt;/g' -e 's/"/\&quot;/g'; }
fmt_time() { date -d "@$1" '+%Y-%m-%d %H:%M:%S' 2>/dev/null || echo "$1"; }
ago() {
    local s=$(( $(date +%s) - $1 ))
    if [ "$s" -lt 60 ]; then echo "${s} s ago"
    elif [ "$s" -lt 3600 ]; then echo "$((s / 60)) min ago"
    elif [ "$s" -lt 86400 ]; then echo "$((s / 3600)) h ago"
    else echo "$((s / 86400)) d ago"; fi
}

agent_version=$(sed -n 's/^ *echo "Version: \(.*\)"$/\1/p' /usr/bin/check_mk_agent | head -1)
host="${HOST_IP:-<IP of this machine>}"

printf 'Content-Type: text/html; charset=utf-8\r\n\r\n'

# --- raw agent output on request (?output) -----------------------------------
if [ "${QUERY_STRING}" = "output" ]; then
    cat <<EOF
<!DOCTYPE html><html><head><meta charset="utf-8"><title>Agent output</title>
<style>body{font:13px/1.4 monospace;margin:16px;background:#111;color:#ddd}a{color:#4fc3f7}</style></head><body>
<p><a href="./">&larr; Back</a> &mdash; exactly what Checkmk receives (before encryption)</p><pre>
EOF
    MK_HOST_VIEW=1 /usr/bin/check_mk_agent 2>/dev/null | esc
    echo "</pre></body></html>"
    exit 0
fi

# --- last queries -------------------------------------------------------------
last_ok=$(awk '$3=="ok"{t=$1} END{print t}' "$LOG" 2>/dev/null)
rows=$(tail -n 15 "$LOG" 2>/dev/null | tac | while read -r ts peer result secs; do
    [ -n "$ts" ] || continue
    if [ "$result" = "ok" ]; then badge='<span class="b ok">answered</span>'; dur="${secs} s"
    else badge='<span class="b warn">refused (only_from)</span>'; dur="&ndash;"; fi
    printf '<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>\n' \
        "$(fmt_time "$ts")" "$(printf '%s' "$peer" | esc)" "$badge" "$dur"
done)

if [ -n "$last_ok" ]; then
    state='<span class="b ok">Running</span>'
    state_text="Last query by Checkmk: $(fmt_time "$last_ok") ($(ago "$last_ok"))"
else
    state='<span class="b info">Waiting</span>'
    state_text="Running, but no query from Checkmk yet."
fi

if [ "$ENCRYPTED" = "yes" ]; then enc='<span class="b ok">on</span>'
else enc='<span class="b warn">off</span> &ndash; set <code>encryption_secret</code> in the app configuration'; fi
if [ -n "$ONLY_FROM" ]; then allowed="$(printf '%s' "$ONLY_FROM" | esc)"
else allowed='<span class="b warn">everybody</span> &ndash; set <code>only_from</code> to your Checkmk server'; fi

cat <<EOF
<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Checkmk Agent</title>
<style>
:root{--bg:#fafafa;--card:#fff;--fg:#212121;--mut:#666;--line:#e0e0e0;--acc:#03a9f4}
@media (prefers-color-scheme:dark){:root{--bg:#111;--card:#1c1c1c;--fg:#e1e1e1;--mut:#9e9e9e;--line:#333}}
body{margin:0;padding:16px;background:var(--bg);color:var(--fg);font:14px/1.5 Roboto,-apple-system,"Segoe UI",sans-serif}
.wrap{max-width:960px;margin:0 auto}
h1{font-size:22px;margin:4px 0 16px}h2{font-size:16px;margin:0 0 12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 20px;margin-bottom:16px}
table{border-collapse:collapse;width:100%}td,th{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line)}
th{color:var(--mut);font-weight:500}.kv td:first-child{color:var(--mut);width:180px}
.b{display:inline-block;padding:1px 8px;border-radius:10px;font-size:12px;font-weight:600}
.ok{background:#43a04722;color:#43a047}.warn{background:#ffa00022;color:#f57c00}.info{background:#03a9f422;color:#0288d1}
code{background:#8882;padding:1px 5px;border-radius:4px}a{color:var(--acc)}ol{padding-left:20px}li{margin:4px 0}
.mut{color:var(--mut)}
</style></head><body><div class="wrap">
<h1>Checkmk Agent ${state}</h1>
<div class="card"><p style="margin:0">${state_text}</p></div>

<div class="card"><h2>Agent</h2><table class="kv">
<tr><td>Address</td><td><code>$(printf '%s' "$host" | esc):${PORT}</code> (TCP)</td></tr>
<tr><td>Encryption</td><td>${enc}</td></tr>
<tr><td>Allowed clients</td><td>${allowed}</td></tr>
<tr><td>Checkmk agent</td><td>$(printf '%s' "${agent_version:-?}" | esc)</td></tr>
<tr><td>Started</td><td>$([ -n "$STARTED" ] && echo "$(fmt_time "$STARTED") ($(ago "$STARTED"))")</td></tr>
<tr><td>App version</td><td>$(printf '%s' "$APP_VERSION" | esc)</td></tr>
<tr><td>Agent output</td><td><a href="./?output">show what Checkmk receives</a> <span class="mut">(takes a few seconds)</span></td></tr>
</table></div>

<div class="card"><h2>Last queries</h2>
$(if [ -n "$rows" ]; then echo "<table><tr><th>Time</th><th>Client</th><th>Result</th><th>Duration</th></tr>${rows}</table>"; else echo '<p class="mut">No queries since the app started.</p>'; fi)
</div>

<div class="card"><h2>Add this machine to Checkmk</h2><ol>
<li>Install the extension package <b>homeassistant_agent</b> in Checkmk
 (<a href="https://gitlab.thatsallmine.de/checkmk1/checkmk_homeassistant_agent/-/releases" target="_blank" rel="noopener">download</a>)
 &ndash; it adds the Home Assistant services: versions, updates, repairs, backup and apps.</li>
<li>Create a host with the IP address <code>$(printf '%s' "$host" | esc)</code>.</li>
$(if [ "$ENCRYPTED" = "yes" ]; then echo '<li>Add the rule <i>Setup &gt; Agents &gt; Agent access rules &gt; Symmetric encryption (Linux, Solaris, Windows)</i> for this host with the same secret as in the app configuration.</li>'; fi)
<li>Run the service discovery and activate the changes.</li>
</ol></div>

<div class="card"><h2>About Checkmk</h2>
<p>Checkmk monitors servers, networks, applications, cloud and containers &ndash; and now your
Home Assistant too: thousands of checks out of the box, automatic service discovery, graphs,
notifications and dashboards. The free <b>Checkmk Community</b> edition is enough to monitor
this machine.</p>
<p><a href="https://checkmk.com" target="_blank" rel="noopener">checkmk.com</a> &middot;
<a href="https://checkmk.com/download" target="_blank" rel="noopener">Download</a> &middot;
<a href="https://docs.checkmk.com" target="_blank" rel="noopener">Documentation</a></p>
<p class="mut" style="font-size:12px">Checkmk and the Checkmk logo are trademarks of Checkmk GmbH. This app is a private project and not an official Checkmk GmbH product.</p>
</div>
</div></body></html>
EOF
