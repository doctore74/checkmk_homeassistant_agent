ARG BUILD_FROM
FROM ${BUILD_FROM}

ARG BUILD_ARCH
ARG BUILD_VERSION
LABEL io.hass.type="app" \
      io.hass.name="Checkmk Agent" \
      io.hass.arch="${BUILD_ARCH}" \
      io.hass.version="${BUILD_VERSION}" \
      org.opencontainers.image.source="https://gitlab.thatsallmine.de/checkmk1/checkmk_homeassistant_agent" \
      org.opencontainers.image.licenses="GPL-2.0-only"

# Upstream Checkmk Linux agent, pinned; bump together with the tested Checkmk version.
ARG CMK_AGENT_REF=v2.5.0p22

RUN apk add --no-cache busybox-extras bash grep socat curl jq openssl coreutils procps ethtool \
 && curl -fsSL -o /usr/bin/check_mk_agent \
    "https://raw.githubusercontent.com/Checkmk/checkmk/${CMK_AGENT_REF}/agents/check_mk_agent.linux" \
 && sed -i '1s|^#!.*|#!/bin/bash|' /usr/bin/check_mk_agent \
 && grep -q 'if \[ -f /.dockerenv \]; then' /usr/bin/check_mk_agent \
 && sed -i 's|if \[ -f /.dockerenv \]; then|if [ -f /.dockerenv ] \&\& [ -z "${MK_HOST_VIEW}" ]; then|' /usr/bin/check_mk_agent \
 && grep -q 'excludefs="-x smbfs ' /usr/bin/check_mk_agent \
 && sed -i 's|excludefs="-x smbfs |excludefs="-x overlay -x smbfs |' /usr/bin/check_mk_agent \
 && awk -v ref="${CMK_AGENT_REF}" '{ print } /conditions defined in the file COPYING/ { \
      print "# MODIFIED by the checkmk_homeassistant_agent project at build time:"; \
      print "# line 1 shebang changed from \"#!/bin/sh\" to \"#!/bin/bash\", and the"; \
      print "# /.dockerenv check skipped when MK_HOST_VIEW is set (the app reports the host),"; \
      print "# and overlay added to the df exclusions (the app container root, same disk as /data)."; \
      print "# Everything else is unmodified from upstream Checkmk " ref "." }' \
    /usr/bin/check_mk_agent > /tmp/a && mv /tmp/a /usr/bin/check_mk_agent \
 && chmod 755 /usr/bin/check_mk_agent

COPY rootfs /
RUN chmod 755 /run.sh /usr/bin/cmk-agent-wrapper /usr/lib/check_mk_agent/plugins/* /var/www/cgi-bin/*

CMD ["/run.sh"]
