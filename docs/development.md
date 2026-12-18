# Development and verification

All GitHub Actions workflows are manually dispatched during initial development. No push, pull request, schedule, tag or chained workflow triggers. The verification workflow runs the shared local checks; the build workflow repeats those checks before packaging and smoke-testing the image. Container publication requires the explicit `publish_container` input and uses the exact tested platform images. Cancel redundant runs and do not publish development images by default.

The monorepo contains integration/, apps/, engine/, protocol/ and tests/. Distribution packages may have a different layout to meet Home Assistant requirements. Use a root build context for the Engine container and publish the same tested image for the app and standalone deployment.

## Local verification

Use Linux and Python 3.14.2 or newer in the 3.14 series and install the pinned test environment with `python -m pip install -r requirements-dev.txt`. Run `python scripts/verify.py` for compilation, Ruff, Engine and Home Assistant tests, deterministic package validation, and JSON/YAML parsing. With Docker available, run `bash scripts/container_smoke.sh IMAGE` against a locally built image. The build workflow runs these same checks and the container smoke test; the verification workflow never builds or publishes images.

Run the full verification suite on Linux or WSL2. Home Assistant's test harness imports POSIX-only modules and cannot run on native Windows; on Windows, passing Engine and package tests do not verify the Core config flow.

The alpha implements the HTTPS health/protocol endpoints, staged pairing, credential rotation, Supervisor discovery, and the Core setup flow. Automated local tests do not establish that the app installs or discovers correctly on real HA OS; that remains a manual acceptance gate.

Use available, authorized devices dynamically. Track device and entity registry changes, sensor quality, availability and provenance. New sensors can improve capabilities after authorization. Do not equate room occupancy with an identified resident. Personal learning is opt-in and must support deletion and correction.

## Alpha installation status

See [current readiness](alpha-readiness.md), [installation](installation.md) and [release preparation](release-preparation.md). The owner performs practical HA acceptance; a new local Windows HA installation is not required for this phase. Native Windows verification uses the complete executable subset plus productive HTTPS pairing regressions. The existing Linux workflow retains the full HA test suite as a pre-publication gate.

Administrator codes are no longer logged. App pairing uses its protected `pairing_code` option; standalone generated codes are available only in the private data directory. The private Core journal is durable before remote activation and supports replay after interruption. Never delete it to work around a failed setup.

## Repeatable Linux verification

Use an existing Linux installation or a regular WSL2 distribution. Do not install project dependencies into Windows system Python or into Docker Desktop's internal system distribution. Install Python 3.14.2+ (3.14 series), its venv support, OpenSSL, Git, and Bash using that distribution's supported installation method. The pinned HA 2026.10.4 environment cannot be installed with Python 3.13. No dependency or Python requirement should be bypassed.

From the repository root:

```bash
git switch foundation/manual-verification
bash scripts/linux_verify.sh
# With a working Docker Linux daemon:
docker build --platform linux/amd64 -t ahi-engine:verification .
source .venv-linux/bin/activate
bash scripts/container_smoke.sh ahi-engine:verification
```

The script creates `.venv-linux`, installs `requirements-dev.txt`, runs `pip check`, and calls the complete `scripts/verify.py` without excluding the HA tests. It does not install system packages or start GitHub Actions. Retain the output, `git rev-parse HEAD`, Python/HA versions and tested image ID. A blocked or failed check is not a pass. Engine-only Windows results must stay separate from the full Linux suite.

## Manual workflows and the default branch

At the initial audit, `main` was `03cba5e9f4d39f9d952c01cb16ab3e21ca5a0b22` and had no workflow files. The two workflows exist only on the development branch. No workflows were started during this phase.

After separate explicit approval, a maintainer can copy only `.github/workflows/ci.yml` and `.github/workflows/build.yml` onto `main` in a focused commit. Review that exact diff before updating `main`; do not merge the development branch to enable the buttons. When dispatching later, select `foundation/manual-verification` as the workflow branch, because `main` does not yet contain the implementation or test scripts. Recheck the selected commit before running. The WSL2 route above needs no default-branch change.

The build defaults remain `publish_container: false` and `arm64: false`. Publication explicitly requires and tests both architectures. Saved images, their archive checksums, and tested image IDs are transferred to the publish job; checksums, IDs and platforms are checked before login/push. The publish job contains no image rebuild. This workflow has been reviewed and parsed, not executed or publication-tested.

### Energy panel

Run `node --test tests/energy-panel.test.mjs` with Node.js 22 or newer alongside the Python checks. These tests exercise panel logic with a small DOM substitute. Check real rendering, administrator visibility and Recorder totals on HA OS using the live checklist.
