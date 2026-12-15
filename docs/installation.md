# Installation

This is an alpha development branch, not a released installation. Core and Engine are version `0.1.0-alpha.1`; Home Assistant Core `2026.10.4` or newer is required. The branch has not been merged into `main`, and `ghcr.io/blueicewolf/ahi-engine:0.1.0-alpha.1` has not been published. The normal HA OS app repository installation is therefore not currently available. HA OS installation and end-to-end pairing have not been verified in this environment.

## Home Assistant OS

When the matching app image and repository branch are available, install **AHI Engine**, enable `pairing_enabled`, and start the app. In the administrator-only app logs, copy the five-minute pairing code and SHA-256 certificate fingerprint into the Core setup flow after confirming the discovered Engine. Core generates and stores the permanent key automatically. Pairing closes after successful setup; disable the option before restarting the app to avoid opening another window. Until then, follow [the acceptance checklist](acceptance-test.md) only on a test HA OS installation; this workflow is not verified.

The app uses Supervisor discovery with the `adaptive_home_intelligence` service. Discovery only locates the app; identity and certificates are checked afterward.

## Install Core from the ZIP

The manually built integration archive is named `adaptive_home_intelligence-0.1.0-alpha.1.zip`. Extract its contents into the Home Assistant configuration directory (`/config`), preserving the archive's `custom_components/adaptive_home_intelligence/` path. The manifest must end up at `/config/custom_components/adaptive_home_intelligence/manifest.json`; then restart Home Assistant Core. The ZIP is a development artifact, not currently published for normal installation.

## Standalone Docker (local development only)

```powershell
docker compose up --build
```

The default Compose binding is loopback-only on `127.0.0.1:8443`. Engine data persists in the `ahi-engine-data` volume. Use Home Assistant Core `2026.10.4` or newer.

In PowerShell, opt into one pairing window with:

```powershell
$env:AHI_PAIRING_ENABLED = "true"
docker compose up --build -d
docker compose logs ahi-engine
```

If no `AHI_PAIRING_CODE` is set, the Engine generates a temporary code and writes it and the certificate fingerprint to the container logs. The window expires after five minutes and closes after successful enrollment. Logs are sensitive while pairing is active; do not share them. After setup, run `$env:AHI_PAIRING_ENABLED = "false"` and `docker compose up --force-recreate -d` to keep a restart from opening another window.

Use the fingerprint printed in the container logs to configure Core. Do not disable certificate validation.

## Troubleshooting

- **App not visible:** the development branch is not merged and the image is not published; install only from a deliberately prepared test repository.
- **Image unavailable:** build locally from the repository root or wait for an explicitly reviewed publication.
- **Container starts unsuccessfully:** inspect container logs and confirm `/data` is a writable persistent volume.
- **Engine not found:** verify the app is running and check Supervisor/Zeroconf discovery; manual HTTPS configuration still requires a verified fingerprint.
- **Pairing expired:** restart with pairing enabled to create a fresh five-minute administrator code; disable pairing again after setup.
- **Certificate changed:** explicit re-verification is required; update the fingerprint only after confirming the new certificate.
- **Key invalid or revoked:** perform reauthentication and a new authorized pairing.
- **Protocol incompatible:** use matching Core and Engine component versions.
- **Connection lost:** the Coordinator retries periodically; ordinary Home Assistant operations remain independent.
- **Reset pairing:** revoke or remove the Engine credential and pair again explicitly.
- **Data backup:** back up `/data`; it contains certificates and credential digests, not household data in the current alpha.
- **Remove data:** stop the Engine and delete only the selected persistent data volume or app data directory.
