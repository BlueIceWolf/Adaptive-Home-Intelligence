# Install Adaptive Home Intelligence Core 0.1.0 Alpha 4

[Deutsche Anleitung](installation-de.md) · [Experimental prerelease](https://github.com/BlueIceWolf/Adaptive-Home-Intelligence/releases/tag/v0.1.0-alpha.4) · [Live-test checklist](live-test.md)

This experimental alpha observes connection status and optionally approved energy sources. It does not control devices, modify automations, collect resident profiles, require a model or transmit household data to an external provider. Practical HA OS, HACS and hardware acceptance is performed by the owner; successful automated tests do not establish production readiness.

## AHI Energy dashboard

Restart HA after upgrading Core. As an administrator open **AHI Energy** in the sidebar. Alpha 3 selections are retained. Reselect all desired sources when replacing a selection. The dashboard refreshes every five seconds and suggests missing roles based on approved sources only. It flags outages, unexpected signs and possible overlaps. A jump means absolute power exceeds five times the median of the previous six displayed samples by a rise of at least 1 kW over that median. A normal load change can trigger this. Samples stay in the visible panel.

**Allow and compare** requests one local Recorder lookup for that meter only. It compares changes in HA statistical sums on the last two completed local days, requiring all five-minute intervals and the preceding baseline. Missing history or unavailable Recorder yields no comparison. Import and generation are separate from home consumption. Hide clears the result. Revocation takes effect on the next refresh. AHI stores no history. HA OS acceptance is pending.

## Guided energy sensor selection

Core 0.1.0-alpha.4 works with the existing Engine 0.1.0-alpha.2; no Engine update or new pairing is needed for this feature. Update Core in HACS to `v0.1.0-alpha.4` and restart HA. Back up your HA configuration before updating.

Open the AHI integration options and choose **Find suitable energy sensors**. First allow the local metadata search. AHI proposes sensors by explicit power/energy device class and supported unit; it does not read their values for discovery or assign roles automatically. The proposal list explains both categories, shows up to 200 candidates and preselects none. For the first test choose one power sensor and, if available, one energy meter (maximum 16 sources). For each source, explicitly choose household consumption, grid import/export/exchange, PV generation, individual device, or unassigned. Names can suggest a role for manual review. Confirm the exact selection and meanings in a separate step.

The **Energy sensor selection** entity shows Disabled, Ready, Partially available, No valid readings or Invalid selection. Its attributes distinguish selected, ready, missing, unavailable, changed and invalid sources. Changes to a selected type or unit require review; unknown values are never treated as zero. Only selected readings are checked locally. No household values go to Engine or external services, and diagnostics/status attributes contain counts only. There is no summing overlapping meters, AI, household history database or device control in this feature.

Choose **Disable energy observation** and confirm to revoke the selection. The original HA sensors are not modified. Reopening the search requires fresh metadata-scan consent; an existing selection stays active until replacement or revocation. A renamed or removed source requires reviewing the selection. The HA configuration backup includes approved source IDs, device classes, units and confirmed roles. Existing selections without roles stay valid and are treated as unassigned.

After approval, reopen the integration options and choose **Reading preview and check report**. Only the saved approval is read; an unconfirmed draft selection does not appear. Each source shows the current numeric value, approved unit, confirmed meaning, last HA report in UTC, result and a concrete next step. **Refresh** requests a new snapshot. Changed units are shown but no value is read under the old scope. Invalid raw text is not echoed.

The last HA report is not necessarily the device measurement time: some source integrations do not report unchanged values again. An old timestamp alone does not trigger a fault. Checks cover availability, metadata and finite numbers, not physical measurement accuracy. Values are displayed separately and never added together. Preview readings stay in the transient options dialog and are not written into configuration, status attributes or diagnostics.

Practical UI acceptance of this new flow is still pending with the owner. The older Linux verification report for alpha.2 does not verify this feature.

## Requirements and installation sources

- Home Assistant Core 2026.10.4 or newer; Home Assistant OS/Supervisor is needed for the App route. Newer HA releases remain subject to the live checklist.
- AMD64 or ARM64/AArch64. The App and standalone container use the same multiarch image: `ghcr.io/blueicewolf/ahi-engine:0.1.0-alpha.2`.
- App repository: `https://github.com/BlueIceWolf/Adaptive-Home-Intelligence`.
- HACS custom repository: `https://github.com/BlueIceWolf/Adaptive-Home-Intelligence`, category Integration. HACS is optional; the manual ZIP is an alternative.
- Use only matching release assets and their SHA-256 files from [v0.1.0-alpha.4](https://github.com/BlueIceWolf/Adaptive-Home-Intelligence/releases/tag/v0.1.0-alpha.4). Back up HA and keep the first test separate from critical home functions.

## Update from 0.1.0-alpha.1

Refresh App updates, update **AHI Engine to 0.1.0-alpha.2**, and start it. This fixes startup with private Supervisor options. Retain the App data; uninstalling is not required. If Core is already installed, update it to `v0.1.0-alpha.4` in HACS and restart HA. Protocol remains 1.0; identity and pairing are preserved. Check connection status afterwards.

## First setup

1. [Add the App repository](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FBlueIceWolf%2FAdaptive-Home-Intelligence), or open Settings > Apps > Install app > Repositories and enter the repository URL above. Keep this URL stable; do not switch to a branch URL during an installation.
2. Install **AHI Engine**, enable Start on boot, and start it. Leave host networking, privileged mode and Home Assistant API access disabled. Check that the App starts successfully.
3. [Open the HACS repository](https://my.home-assistant.io/redirect/hacs_repository/?owner=BlueIceWolf&repository=Adaptive-Home-Intelligence&category=integration), or add the URL as a custom Integration repository in HACS. Show prereleases and choose `v0.1.0-alpha.4`. HACS installs `adaptive_home_intelligence-hacs.zip`. On newer HA versions the corresponding page may be labelled Marketplace.
4. Restart Home Assistant when installation is complete.
5. [Add the integration](https://my.home-assistant.io/redirect/config_flow_start/?domain=adaptive_home_intelligence), or accept the discovered **Adaptive Home Intelligence** Engine in Settings > Devices & services. If discovery is absent, use manual HTTPS setup with the reachable App hostname/standalone address; do not guess an installation-specific hostname.
6. In the Engine App configuration, set a fresh random `pairing_code` in the protected field (preferably 32 ASCII characters), enable `pairing_enabled`, and restart Engine. The authorization window lasts five minutes. Copy the public SHA-256 certificate fingerprint from its trusted App log, verify it in the Core flow, and enter the administrator code you configured. Core generates and stores the permanent 256-bit key automatically; never copy that key yourself.
7. After successful pairing, disable `pairing_enabled` and clear `pairing_code` in App configuration. Subsequent restarts use the persisted credential. Administrator codes and private keys are never printed in system logs.
8. Check eight sensors and two binary sensors: Core `0.1.0-alpha.4`, Engine `0.1.0-alpha.2`, protocol `1.0`, connected/compatible and reachable/authenticated. The last-error value may be empty. Follow the [live checklist](live-test.md) for HA/Engine restart, outage, diagnostics and removal tests.

These My Home Assistant links use the official redirect service and ask for your own HA address. They do not provide remote access to your installation. If a link is unavailable on your HA version, use the equivalent UI steps above.

## Manual Core installation

Download [`adaptive_home_intelligence-0.1.0-alpha.4.zip`](https://github.com/BlueIceWolf/Adaptive-Home-Intelligence/releases/download/v0.1.0-alpha.4/adaptive_home_intelligence-0.1.0-alpha.4.zip) and its `.sha256` file. Verify with `sha256sum --check FILE.sha256` on Linux or `Get-FileHash FILE.zip -Algorithm SHA256` on Windows. Extract into `/config`, preserving `custom_components/adaptive_home_intelligence/`, and restart HA. The resulting manifest must be `/config/custom_components/adaptive_home_intelligence/manifest.json`.

Do not manually extract the flat HACS archive into `/config`: HACS extracts that separate asset into the integration domain directory. The root repository manifest is HACS metadata checked against the canonical source under `integration/`; it is not a second implementation.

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

To load a workflow artifact, first check its `SHA256SUMS`, then `gzip -dc ahi-engine-amd64.tar.gz | docker load` (use ARM64 on an ARM64 host). The saved tag is `ghcr.io/blueicewolf/ahi-engine:0.1.0-alpha.2-amd64` or `...-arm64`.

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
