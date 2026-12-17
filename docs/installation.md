# Alpha installation

Core and Engine remain `0.1.0-alpha.1`, protocol `1.0`. This is a technical observation-only alpha: no AI provider, resident learning, entity control or automation changes are implemented. The current source is prepared for an explicitly authorized manual build; the owner performs HA UI/App installation acceptance. See [the live checklist](live-test.md) and [current verification record](alpha-readiness.md).

## What is available

- The manual ZIP is built locally and by the existing Build workflow. It extracts directly into `/config`.
- HACS release installation is prepared through `hacs.json`, the root manifest metadata and a separate flat ZIP. It is not a confirmed HACS installation. HACS requires a published GitHub release containing the matching asset; the default branch is deliberately hidden as a download source. Adding the repository before that release exists is insufficient.
- The HA App repository points to a GHCR multiarch image. App installation requires the tested image to be published and accessible to Supervisor. No publication or merge is performed by preparing these files.
- Standalone Docker uses the same root Dockerfile and tested image. AMD64 is always built by Build; ARM64 is optional unless publication was explicitly selected, in which case both are built and smoke-tested.

The repository currently has neither an approved alpha publication nor a proven HA OS installation. Do not substitute an untested image or disable TLS verification to make installation proceed.

## Build and publication gates

See [release preparation](release-preparation.md). The existing workflows are manual-only. Initial Build defaults remain `publish_container: false`, `arm64: false`; select ARM64 explicitly when preparing both architectures. Build runs the full Linux suite and packages Core, then builds and smoke-tests the images. Package/image artifacts are available without publication. Publication requires a separate explicit selection and uses only the saved, checked images from that same successful run.

The supported test target is HA Core 2026.10.4 with Python 3.14.2+ on Linux. A newer HA installation must be recorded and checked by the owner. Native Windows tests of the production pairing client/server do not verify HA's UI or lifecycle.

## Home Assistant App

1. Back up the separate HA installation. Use Settings > Apps > Install app > Repositories. After the approved merge, add `https://github.com/BlueIceWolf/Adaptive-Home-Intelligence`. For a deliberately approved branch test, use `https://github.com/BlueIceWolf/Adaptive-Home-Intelligence#foundation/manual-verification`. Keep one URL throughout the test: changing the branch changes the Supervisor repository ID and app data location.
2. Install **AHI Engine** only after its matching registry image is available. The app supports `amd64` and `aarch64`, starts automatically at the application stage and runs the actual Engine without root privileges. Leave privileged mode, host networking, host mounts and HA API permissions disabled.
3. For a new pairing, set `pairing_code` in the protected App configuration field to a fresh random ASCII code, preferably 32 characters or more. Enable `pairing_enabled` and start/restart the app. A supplied code must contain 16–128 ASCII characters. Empty codes are rejected in app mode when pairing is enabled.
4. Copy only the public SHA-256 certificate fingerprint from the app log. Administrator codes, permanent keys and Supervisor tokens are not printed to system logs. Use the code you set in App configuration when Core requests authorization.
5. Pair within five minutes. Disable `pairing_enabled` and clear `pairing_code` after completion; an active window also closes after a committed transaction. A later intentional repair needs a fresh window/code. Ordinary restarts with pairing disabled retain the connection.

The App uses only `/addons/self/info` and discovery registration/removal. These documented endpoints do not require general Supervisor API access. `homeassistant_api` and `hassio_api` remain false. Discovery conveys a location and ID, not certificate trust.

## Core: manual ZIP

Use `adaptive_home_intelligence-0.1.0-alpha.1.zip`, not the HACS ZIP. Compare its SHA-256 against its `.sha256` file. On Linux use `sha256sum --check FILE.sha256`; on Windows use `Get-FileHash FILE.zip -Algorithm SHA256`.

Extract into the HA configuration directory. The manifest must become `/config/custom_components/adaptive_home_intelligence/manifest.json`. Restart HA Core. Do not create an extra nested directory. The archive includes the unchanged project license and DE/EN translations.

## Core: HACS (prepared, not live-tested)

After an approved prerelease has been published, add `BlueIceWolf/Adaptive-Home-Intelligence` to HACS custom repositories as **Integration**. Show prereleases, select `0.1.0-alpha.1`, and let HACS install `adaptive_home_intelligence-hacs.zip`. Restart HA if requested. This asset has `manifest.json`, Python modules and translations at its root because HACS extracts it into the integration directory. It is not the manual `/config` archive.

The source of truth remains `integration/custom_components/adaptive_home_intelligence/`. The root `manifest.json` is HACS discovery metadata and is checked against the canonical manifest by the package builder. No second Python implementation is maintained at the repository root. See the [HACS release configuration](https://hacs.dev/docs/publish/start/) and [integration requirements](https://hacs.dev/docs/publish/integration/).

## Pairing and recovery in HA

1. Open Settings > Devices & services and accept the discovered Engine. If it is not discovered, select Add integration > Adaptive Home Intelligence and enter its reachable HTTPS base URL. Supervisor supplies the internal hostname; do not guess an installation-specific hostname or expose a host port unnecessarily.
2. Verify the SHA-256 fingerprint against the trusted app log before entering the administrator code. Core generates its own permanent 256-bit key. Users never copy that permanent key.
3. Core atomically writes its private pairing journal before asking Engine to activate the candidate key. The journal lives at `/config/.storage/adaptive_home_intelligence.pairings`. Config entries retain connection metadata and installation identity, not a second copy of the key.
4. A connection loss preserves the transaction. An existing entry resumes automatically on reconnect/startup. If entry creation itself was interrupted, open Add integration again with the same verified URL/fingerprint; the saved transaction/key is reused. Leave the administrator-code field empty when resuming an already authorized, unexpired transaction. Expired or conflicting transactions require fresh authorization.
5. For a revoked/lost credential or changed certificate/address, use the integration menu's Reconfigure/reauthentication flow. Verify the same Engine identity and new fingerprint through the trusted channel; supply a fresh code. Manual setup also has an explicit Replace saved pairing option for repairing an interrupted setup that never created an entry. Recovery requires administrator approval and invalidates the previous key after durable commit.
6. Confirm all nine status entities: two binary sensors for reachability/authentication, and seven sensors for Core/Engine/protocol versions, connection status, last success, compatibility and last error. The last-error value may be empty; operational values must not remain unavailable.

A syntactically valid import is not a verified HA integration. Config flow, real discovery delivery, Options/Reconfigure, entity registration, unload/reload and diagnostics remain owner live-test items.

## Standalone Docker

Build from the repository root using Docker BuildKit, or load the tested image artifact from the manual Build. The image is identical to the App image; its architecture labels distinguish AMD64 from AArch64.

```bash
docker build --platform linux/amd64 -t ahi-engine:verification .
source .venv-linux/bin/activate
bash scripts/container_smoke.sh ahi-engine:verification
```

To load a workflow artifact, first check its `SHA256SUMS`, then `gzip -dc ahi-engine-amd64.tar.gz | docker load` (use ARM64 on an ARM64 host). The saved tag is `ghcr.io/blueicewolf/ahi-engine:0.1.0-alpha.1-amd64` or `...-arm64`.

Run the tested tag with a named volume and a private interface binding. For a same-host test:

```bash
docker volume create ahi-alpha-data
docker run -d --name ahi-alpha --volume ahi-alpha-data:/data \
  --publish 127.0.0.1:8443:8443 --env AHI_PAIRING_ENABLED=true ahi-engine:verification
docker exec --user 10001 ahi-alpha cat /data/pairing_authorization.json
docker logs ahi-alpha
```

In standalone mode an omitted code is generated into that private file, never into logs. The fingerprint is public and appears in the log. Treat the private file as a secret and do not share its output. Alternatively supply a random `AHI_PAIRING_CODE` through your deployment's secret configuration. Set pairing false and recreate only the container with the same volume after setup. The entrypoint also supports an explicitly mounted, absolute `AHI_DATA_DIR`.

A separate HA machine cannot reach the Docker host's loopback address. Bind only the intended private LAN interface and restrict the port to the test HA machine if a separate host is used. Do not expose this alpha to the Internet. The Engine's HTTPS certificate/pin remains mandatory across private networks too. Compose's supplied default is loopback-only.

## Removal, backup and updates

Remove the integration while Engine is reachable, before removing its Python files through HACS or manual deletion. The removal hook durably records the intent, cancels pending transactions and revokes the active key. A lost response can be retried idempotently. If Engine is offline, its key cannot be remotely revoked at that moment; the local journal retains the request when storage is writable. Reconnect and retry setup/removal to complete revocation. Keep Engine stopped until that cleanup or a fresh administrator repair completes. Storage errors are logged as incomplete removal, never as success.

Back up both the HA configuration including the private `.storage` journal and the full Engine data volume (identity, certificate/private key and credential hashes). Protect both backups as credentials. Stop Engine before a file-level backup. Restore a matching pair with pairing disabled, verify the fingerprint/ID, then check authenticated reconnection. Do not run two restored Engines with the same identity concurrently. If the journal is lost but the config entry remains, explicit recovery reuses its installation ID and replaces the old key. If both HA metadata and journal are lost, restore a protected backup or deliberately reset the selected Engine's pairings before a new installation.

Core and Engine may be updated independently when protocol major version 1 remains compatible. New first-time/resumable pairing and authenticated removal require the Engine's `durable_pairing_v1` support; update Engine before using them with the new Core. Existing keys from older development versions migrate into the private journal without re-pairing. Incompatible protocol data is refused; there is no plaintext or old-bootstrap fallback. Engine storage migrates old formats 1/2 to 3; do not downgrade it without a matching backup.
