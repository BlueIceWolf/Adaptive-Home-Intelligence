# Engine app

The same Engine implementation and multiarch image serve Home Assistant App and standalone Docker installations. App data in `/data` contains the persistent identity, TLS certificate/private key and credential hashes/transactions. The runtime drops privileges before Python starts. There are no Home Assistant API credentials or device-control operations.

Pairing is disabled by default. For a fresh five-minute administrator window, set a random 16–128-character ASCII `pairing_code` in the protected App configuration field, then enable `pairing_enabled` and start/restart. Confirm the public certificate fingerprint from the App log in Core. Disable pairing and clear the App code afterward. Codes and permanent keys are never printed to system logs. Existing pairings reconnect with the option disabled.

The Supervisor token is used only for documented self-info and discovery operations; no broader API permission is requested. Startup and image healthchecks verify the local HTTPS service using its actual certificate and Engine ID. Native App installation/restart/discovery remain live-test items; see [installation](../../docs/installation.md) and [the owner checklist](../../docs/live-test.md).
