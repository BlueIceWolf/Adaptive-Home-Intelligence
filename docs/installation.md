# Installation

This alpha version is suitable for local verification only. HA OS installation and end-to-end pairing have not been verified in this environment.

## Home Assistant OS

1. Add this repository as an app repository:
   `https://github.com/BlueIceWolf/Adaptive-Home-Intelligence`
2. Install **AHI Engine** and start it.
3. In the app configuration, enable `pairing_enabled` and set a temporary `pairing_code`. The pairing window ends five minutes after the app starts.
4. Restarting the app is not required after a successful pairing.
5. Disable `pairing_enabled` and clear `pairing_code` after pairing.
6. Install the Core integration by copying `integration/custom_components/adaptive_home_intelligence` into `/config/custom_components/`.
7. Restart Home Assistant.
8. Add **Adaptive Home Intelligence** from Settings > Devices & services.
9. Confirm the discovered app or enter the HTTPS URL.
10. Enter the temporary pairing code and the SHA-256 certificate fingerprint.
11. The integration generates and stores the permanent key automatically.

The app uses Supervisor discovery with the `adaptive_home_intelligence` service. Discovery only locates the app; identity and certificates are checked afterward.

## Standalone Docker

```powershell
docker compose up --build
```

The default Compose binding is loopback-only on `127.0.0.1:8443`. Engine data persists in the `ahi-engine-data` volume.

Set `AHI_PAIRING_ENABLED=true` and `AHI_PAIRING_CODE=<temporary-code>` for the Engine container only when pairing is being performed. The window expires after five minutes. Container startup does not publish pairing secrets.

Use the generated certificate fingerprint to configure Core:

```powershell
openssl x509 -in server.crt -noout -fingerprint -sha256
```

## Troubleshooting

- **Engine not found:** verify the app is running and use manual HTTPS configuration.
- **Pairing expired:** enable pairing again and set a new temporary code.
- **Certificate changed:** explicit re-verification is required; update the fingerprint only after confirming the new certificate.
- **Key invalid or revoked:** perform reauthentication and a new authorized pairing.
- **Protocol incompatible:** use matching Core and Engine component versions.
- **Connection lost:** the Coordinator retries periodically; ordinary Home Assistant operations remain independent.
- **Reset pairing:** revoke or remove the Engine credential and pair again explicitly.
- **Data backup:** back up `/data`; it contains certificates and credential digests, not household data in the current alpha.
- **Remove data:** stop the Engine and delete only the selected persistent data volume or app data directory.
