#!/usr/bin/env bash
# Copyright (C) 2026 Christian Wirtz <doc@snowheaven.de>
# License: GPL-2.0-only, see LICENSE in the repository root.
#
# Builds the homeassistant_agent .mkp inside a throwaway Checkmk site and smoke-tests it.
#
# Usage: ./scripts/build_mkp.sh <checkmk-image-tag>
#   e.g. ./scripts/build_mkp.sh checkmk/check-mk-ultimate:2.5.0p22
#
# Files are copied into the build container via `docker cp`, not a bind mount, so this
# works the same with a remote Docker context or a CI runner using the host's socket.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SITE="mkpbuild"
PACKAGE_NAME="homeassistant_agent"
MKP_VERSION="${MKP_VERSION:-0.1.0-rc1}"
MKP_DOWNLOAD_URL="${MKP_DOWNLOAD_URL:-https://gitlab.thatsallmine.de/checkmk1/checkmk_homeassistant_agent}"

image_tag="${1:?Usage: $0 <checkmk-image-tag>}"
echo "Using Docker context: ${DOCKER_CONTEXT:-$(docker context show)}" >&2
echo "Using image: $image_tag" >&2

inner_script() {
  cat <<'INNER_EOF'
set -euo pipefail
SITE="$1"; PACKAGE_NAME="$2"; MKP_VERSION="$3"; MKP_DOWNLOAD_URL="$4"

omd create --no-tmpfs "$SITE" >/dev/null

PLUGIN_DIR="/omd/sites/$SITE/local/lib/python3/cmk_addons/plugins"
install -d -o "$SITE" -g "$SITE" "$PLUGIN_DIR"
cp -r "/repo/package/cmk_addons/plugins/$PACKAGE_NAME" "$PLUGIN_DIR/$PACKAGE_NAME"
find "$PLUGIN_DIR/$PACKAGE_NAME" -name '__pycache__' -type d -prune -exec rm -rf {} +
find "$PLUGIN_DIR/$PACKAGE_NAME" -name '.gitkeep' -delete
chown -R "$SITE:$SITE" "/omd/sites/$SITE/local"

mkdir -p /repo/dist
su -l "$SITE" -c "bash -s" <<INNER
set -euo pipefail
mkp template "$PACKAGE_NAME" > /tmp/${PACKAGE_NAME}.manifest
# Checkmk 2.4 writes the manifest to tmp/check_mk/<name>.manifest.temp instead of stdout.
if [ -f ~/tmp/check_mk/${PACKAGE_NAME}.manifest.temp ]; then
  cp ~/tmp/check_mk/${PACKAGE_NAME}.manifest.temp /tmp/${PACKAGE_NAME}.manifest
fi
python3 - /tmp/${PACKAGE_NAME}.manifest "$MKP_VERSION" "$MKP_DOWNLOAD_URL" <<'PYEOF'
import ast, sys
path, version, download_url = sys.argv[1:4]
with open(path, encoding="utf-8") as f:
    info = ast.literal_eval(f.read())
info["title"] = "Home Assistant Agent"
info["author"] = "Christian Wirtz <doc@snowheaven.de>"
# Markdown; joined with chr(10) since backslash escapes don't survive the nested heredocs.
info["description"] = chr(10).join([
    "Monitors **Home Assistant** machines (Home Assistant OS and Supervised) together with "
    "the **Checkmk Agent** Home Assistant app, which runs the Checkmk Linux agent on the "
    "machine itself.",
    "",
    "- **Home Assistant**: Core, OS and Supervisor versions, health",
    "- **Updates**: available updates for Core, OS, Supervisor and apps",
    "- **Repairs**: issues reported by the Supervisor",
    "- **Backup**: age of the newest backup",
    "- **Apps**: state, CPU and memory of every running app",
    "",
    "CPU, memory, disks and network come from the standard Linux agent sections. "
    "Works with every edition, including Community.",
    "",
    "I did not develop this MKP officially as an employee of Checkmk GmbH, but rather as a private individual.",
])
info["download_url"] = download_url
info["version"] = version
info["version.min_required"] = "2.4.0"
with open(path, "w", encoding="utf-8") as f:
    f.write(repr(info))
PYEOF
mkp package /tmp/${PACKAGE_NAME}.manifest
mkp show "$PACKAGE_NAME"
INNER

built="$(find "/omd/sites/$SITE" -maxdepth 5 -name "${PACKAGE_NAME}-*.mkp" | head -1)"
[ -n "$built" ] || { echo "ERROR: no .mkp was produced" >&2; exit 1; }
cp "$built" "/repo/dist/$(basename "$built")"

echo '--- cmk-validate-plugins ---'
# The rule spec validation needs the site's automation helper, i.e. a started site.
omd start "$SITE" >/dev/null 2>&1 || true
set +e
validate_out="$(su -l "$SITE" -c 'cmk-validate-plugins' 2>&1)"
set -e
echo "$validate_out"
if echo "$validate_out" | grep -q 'failed(!!)'; then
  echo "ERROR: cmk-validate-plugins reported a failure" >&2
  exit 1
fi

echo '--- smoke test: check plug-ins against a synthetic section ---'
su -l "$SITE" -c "python3 /repo/scripts/_smoke_test_checks.py"

echo '--- smoke test: force the real plug-in loader, check registries ---'
registry_check=$(su -l "$SITE" -c "python3 -c '
import cmk.gui.main_modules as m
if hasattr(m, \"register\"):
    from cmk.ccc.version import edition
    from cmk.utils import paths
    import inspect
    kwargs = {\"debug\": False} if \"debug\" in inspect.signature(m.register).parameters else {}
    m.register(edition(paths.omd_root), **kwargs)
    failed = m.get_failed_plugins()
else:  # Checkmk 2.4
    m.load_plugins()
    from cmk.gui.utils import get_failed_plugins
    failed = get_failed_plugins()
if failed:
    raise SystemExit(f\"failed plugins: {failed}\")
from cmk.gui.watolib.rulespecs import rulespec_registry
for name in (\"checkgroup_parameters:homeassistant_updates\", \"checkgroup_parameters:homeassistant_backup\"):
    if name not in rulespec_registry:
        raise SystemExit(f\"{name} not found in rulespec_registry\")
print(\"OK\")
'" 2>&1 || true)
echo "$registry_check"
grep -q '^OK$' <<<"$registry_check" || { echo "ERROR: rulespec registry check failed" >&2; exit 1; }
INNER_EOF
}

container_id="$(docker create --init --entrypoint sleep "$image_tag" infinity)"
cleanup() { docker rm -f "$container_id" >/dev/null 2>&1 || true; }
trap cleanup EXIT

docker start "$container_id" >/dev/null
docker exec "$container_id" mkdir -p /repo
docker cp "$REPO_ROOT/." "$container_id:/repo"
docker exec "$container_id" bash -c "$(inner_script)" bash "$SITE" "$PACKAGE_NAME" "$MKP_VERSION" "$MKP_DOWNLOAD_URL"

mkdir -p "$REPO_ROOT/dist"
docker cp "$container_id:/repo/dist/." "$REPO_ROOT/dist"
echo "Built: $(ls "$REPO_ROOT"/dist/*.mkp)"
