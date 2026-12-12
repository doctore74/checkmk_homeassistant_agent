# Development

## Layout

| Path | Content |
|---|---|
| `repository.yaml` | Home Assistant app repository |
| `checkmk_agent/` | the app: `config.yaml`, `Dockerfile`, `rootfs/` (start script, `only_from` wrapper, Supervisor plug-in) |
| `package/cmk_addons/plugins/homeassistant_agent/` | the MKP: check plug-ins, rulesets, graphing, checkman |
| `scripts/build_mkp.sh` | builds and tests the MKP in a throwaway Checkmk site |

## Build the MKP

```sh
./scripts/build_mkp.sh "$(./scripts/pull_checkmk_image.sh 2.5.0p22 ultimate)"
```

Runs `cmk-validate-plugins` in a started site, a smoke test of the check plug-ins against a
synthetic section and a check of the real plug-in loader. Result in `dist/`.

## Test the app on a Home Assistant machine

Copy `checkmk_agent/` to `/addons/` on the Home Assistant machine (e.g. via the SSH app) and
**remove the `image:` line** from its `config.yaml`, so the Supervisor builds it locally; then
reload the app store and install **Checkmk Agent** from "Local apps".

## Repositories

- **GitHub** (`doctore74/checkmk_homeassistant_agent`) is the primary repository: code,
  pull requests, issues.
- **gitlab.thatsallmine.de** (`checkmk1/checkmk_homeassistant_agent`) is a mirror that runs the
  CI. The GitHub workflow `.github/workflows/mirror-to-gitlab.yml` pushes every branch and tag
  there (secret `GITLAB_TOKEN`: GitLab project access token, role Maintainer, scope
  `write_repository`). Never push to GitLab directly.
- App images stay in `registry.thatsallmine.de`. Releases are published on both sides; the
  GitLab job `github_release` creates the GitHub release with the MKP (CI variable
  `GITHUB_TOKEN`: fine-grained token for the repository, permission *Contents: write*).

## CI

- every push: shellcheck, `py_compile`, YAML check, secret detection
- tag `vX.Y.Z`: version check (tag = `config.yaml` = `build_mkp.sh` = CHANGELOG section),
  app images for `amd64` and `aarch64` (aarch64 via QEMU) to the project's container registry,
  MKP build (2.5 Ultimate) plus tests on 2.5 Community, 2.4 and the newest 3.0 daily
  (non-blocking), release with the asset `homeassistant_agent-<version>.mkp` and the
  CHANGELOG section as text, on GitLab and on GitHub

## Release

1. CHANGELOG section `## [X.Y.Z] - date`
2. `version: "X.Y.Z"` in `checkmk_agent/config.yaml`, `MKP_VERSION` default in
   `scripts/build_mkp.sh`
3. tag `vX.Y.Z` and push it
