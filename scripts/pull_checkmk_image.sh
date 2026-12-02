#!/usr/bin/env bash
# Copyright (C) 2026 Christian Wirtz <doc@snowheaven.de>
# License: GPL-2.0-only, see LICENSE in the repository root.
#
# Fetches a specific, patch-pinned Checkmk Docker image. Tries `docker pull` of the
# official Docker Hub tag first (checkmk/check-mk-<edition>:<version>): the daemon
# pulls it directly, which matters with a remote Docker context -- the tarball path
# below downloads several GB to the *calling* machine and then streams them to the
# daemon. Falls back to the official download archive + `docker load` if Docker Hub
# has no such tag.
#
# Usage: ./scripts/pull_checkmk_image.sh <version> <edition>
#   e.g. ./scripts/pull_checkmk_image.sh 2.5.0p11 ultimate
#
# Prints the resulting local image reference on its last line, so it can be captured
# with: image="$(./scripts/pull_checkmk_image.sh 2.5.0p11 ultimate)"
set -euo pipefail

VERSION="${1:?Usage: $0 <version> <edition>}"
EDITION="${2:?Usage: $0 <version> <edition>}"

# Uses whatever Docker context is already active (local Docker Desktop, a CI runner's
# own dind service, or a remote context you've pointed Docker at yourself via
# `docker context use`/$DOCKER_CONTEXT). The image is loaded straight into that
# daemon, so build_mkp.sh's own build finds it already there.

HUB_REF="checkmk/check-mk-${EDITION}:${VERSION}"
if docker image inspect "$HUB_REF" >/dev/null 2>&1 || docker pull -q "$HUB_REF" >&2; then
  echo "$HUB_REF"
  exit 0
fi
echo "Docker Hub has no ${HUB_REF}, falling back to the download archive" >&2

URL="https://download.checkmk.com/checkmk/${VERSION}/check-mk-${EDITION}-docker-${VERSION}.tar.gz"
# A full-path template ending in the X's (rather than `-t TEMPLATE`, and with no suffix
# after the X's) is the one mktemp invocation that works identically across GNU,
# BSD/macOS, and BusyBox (Alpine, e.g. the docker:27 CI image): `-t` itself is spelled
# differently enough between them that BusyBox's rejects the GNU/BSD form outright
# ("mktemp: : Invalid argument"), and BSD/macOS only substitutes a trailing run of X's,
# not one followed by a suffix like ".tar.gz". `docker load` doesn't care about the
# file's extension.
TARBALL="$(mktemp "${TMPDIR:-/tmp}/checkmk-image-XXXXXX")"
trap 'rm -f "$TARBALL"' EXIT

echo "Downloading ${URL}" >&2
curl -fsSL "$URL" -o "$TARBALL"

echo "Loading image into Docker" >&2
loaded="$(docker load -i "$TARBALL")"
echo "$loaded" >&2

image_ref="$(echo "$loaded" | sed -n 's/^Loaded image: //p' | tail -1)"
if [ -z "$image_ref" ]; then
  echo "ERROR: could not determine loaded image reference" >&2
  exit 1
fi

echo "$image_ref"
