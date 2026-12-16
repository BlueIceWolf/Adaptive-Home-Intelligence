# Alpha installation on a separate test system

Status: not ready for a practical alpha installation. See [the verification record](verification-phase-2.3.md). No HA OS installation has been performed. Core and Engine remain `0.1.0-alpha.1`, protocol `1.0`; the test target is Home Assistant Core `2026.10.4`. Later HA versions require their own verification.

The development branch contains the app, but the default branch does not. A branch-specific app repository is supported; merging the development branch is not necessary to expose the test listing. The referenced GHCR image was not publicly retrievable during verification (`denied`); this does not distinguish an absent image from a private one. No image or release was published in this phase.

## Maintainer prerequisites

Complete these gates before asking a user to install:

1. Run the full Linux suite using [development.md](development.md), including `tests/test_config_flow_e2e.py` and the persistence/recovery cases.
2. Build the root Dockerfile and pass `scripts/container_smoke.sh` for AMD64. Test ARM64 too before offering both architectures under the version tag. Record source commit, tested image IDs and digests.
3. Resolve the open Core persistence/transaction-completion gate in [the verification record](verification-phase-2.3.md). A successful network response alone is insufficient.
4. Provide the exact tested image through an explicitly approved publication. Do not rebuild in the publish job. The normal HA OS app installation needs a registry image accessible to the Supervisor; a local Docker tag on a developer PC is insufficient.
5. Provide the Core ZIP and its checksum from that same source commit. Confirm that the branch-specific repository resolves to the intended app configuration.

No publication or workflow execution is authorized by this document. Until these gates pass, the steps below are an acceptance procedure, not a confirmed installation result. They require no application code edits by the test user.

## Home Assistant OS test installation (not yet verified)

1. Use a disposable HA OS installation. Record its OS, Supervisor and Core versions and architecture. Create a full backup before adding AHI; keep production devices separate.
2. In Settings > Apps > Install app > Repositories, add:
   `https://github.com/BlueIceWolf/Adaptive-Home-Intelligence#foundation/manual-verification`
   Keep this URL stable during the test: changing the branch changes the Supervisor repository ID. Branch suffixes and nested app directories are documented in the [official repository guide](https://contributors.home-assistant.io/apps/guides/repository/).
3. Install **AHI Engine** only after the registry image gate above passes. Check the version and recorded image digest. Leave host networking, privileged mode and HA API permissions disabled. The app's HTTPS port need not be published to the host; Core uses the internal app hostname.
4. Obtain `adaptive_home_intelligence-0.1.0-alpha.1.zip` and its `.sha256` file. Verify with `sha256sum --check FILE.sha256` on Linux, or `Get-FileHash FILE.zip -Algorithm SHA256` on Windows.
5. Extract the ZIP into the Home Assistant configuration directory (`/config`). The resulting manifest must be `/config/custom_components/adaptive_home_intelligence/manifest.json`, not an extra nested integration folder. The ZIP also contains the project license. Restart Home Assistant Core.
6. Enable the app option `pairing_enabled`, start the Engine and open its administrator-only logs. Compare its SHA-256 certificate fingerprint with the Core flow and copy its temporary administrator code. The code and window expire after five minutes; do not attach these logs to issues or PRs.
7. Accept the discovered Engine in Settings > Devices & services. Discovery supplies the HTTPS address and Engine ID, but is not authentication. Confirm the fingerprint through the trusted local app logs before entering the code. If discovery is absent, use Add integration > Adaptive Home Intelligence and the app hostname from Supervisor app information. Never replace HTTPS with HTTP or bypass certificate verification.
8. Core generates its own 256-bit access key; users never copy it. After setup, disable `pairing_enabled` before another app restart. Successful enrollment closes the current window automatically.
9. Inspect the seven sensors (Engine/Core/protocol versions, connection status, last successful connection, compatibility, last error) and two binary sensors (reachability and authentication). Expect versions `0.1.0-alpha.1` and protocol `1.0`, connected/compatible, and authenticated/reachable on. An empty last error may be unknown. Do not accept entities stuck at unknown/unavailable as a pass.
10. Download diagnostics from the integration menu. Inspect the export for credentials before sharing it. Record only sanitized evidence in [acceptance-test.md](acceptance-test.md).
11. Restart the Engine with pairing disabled, then restart Home Assistant. Engine ID, certificate and the existing paired connection must survive. Temporarily interrupt connectivity and verify unavailable state followed by reconnection. Run the negative certificate, duplicate discovery and reauthentication rows too.

The Supervisor token is used only for `/addons/self/info` and discovery registration/removal. These endpoints require no general Supervisor API permission; `hassio_api` and `homeassistant_api` stay false. See the [Supervisor permission reference](https://contributors.home-assistant.io/apps/supervisor-api/). Engine never receives device-control credentials from Core.

## Standalone container verification (not yet container-tested)

With Linux tests passed and a working Docker Linux daemon:

```bash
docker build --platform linux/amd64 -t ahi-engine:verification .
source .venv-linux/bin/activate
bash scripts/container_smoke.sh ahi-engine:verification
```

Only after smoke succeeds, start that exact local image with a named data volume and one pairing window:

```bash
docker volume create ahi-alpha-data
docker run -d --name ahi-alpha --volume ahi-alpha-data:/data \
  --publish 127.0.0.1:8443:8443 --env AHI_PAIRING_ENABLED=true ahi-engine:verification
docker logs ahi-alpha
```

Loopback is suitable when the test client shares the Docker host. A separate HA OS machine cannot reach that loopback binding. If testing across a private LAN, bind only the intended private host interface and restrict access to the test HA machine using the host firewall. Verify that address and its certificate fingerprint explicitly in Core. Do not expose the port to the Internet or assume Zeroconf crosses Docker/network boundaries.

After pairing, stop and remove only this test container, then recreate it with the same named volume and `AHI_PAIRING_ENABLED=false`. The volume must retain identity, certificate and credential hashes. Do not delete the volume during this restart check. Compose is an alternative local build route; its supplied default port binding is loopback-only.

## Recovery, backup and removal (HA OS not yet verified)

- Wrong fingerprint or changed certificate: stop setup, compare the new fingerprint through the trusted administrator channel, then explicitly reauthenticate. Discovery never changes certificate trust automatically.
- Invalid/lost/revoked key: enable a fresh pairing window and use the integration's reauthentication flow. The dedicated recovery operation consumes fresh administrator authorization and checks the same Engine identity. The previous key must stop working after completion. This server operation was HTTPS-tested; the HA UI path remains unverified.
- Changed address: discovery can update an existing entry only after pinned authenticated identity validation. Otherwise update the HTTPS base URL in Options. An inaccessible or wrong Engine must remain unavailable.
- Backup: stop the Engine before backing up its entire `/data` volume/app data, including identity, certificates, private key and pairing store. Back up the Home Assistant configuration and `.storage` through a full HA backup as well. Protect both backups as credentials; do not publish them.
- Restore: restore both matching Engine data and the HA backup to the test system with pairing disabled. Check identity, fingerprint and authenticated status before allowing ordinary operation. A mismatched backup may need explicitly authorized reauthentication. Never clone the same Engine identity into two concurrently running instances.
- Remove: remove the integration in Devices & services, stop/uninstall the app and remove the test repository. For standalone mode, stop/remove the named test container. Retain the data volume/backup until recovery evidence is complete. Delete app data or the specifically named volume only when deliberate permanent erasure is intended. Confirm ordinary HA automations remain operational.
