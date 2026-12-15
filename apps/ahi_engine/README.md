# Engine app

AHI Engine is packaged as a Home Assistant app and as a standalone container from the same `engine/` implementation.

The app exposes HTTPS on port `8443` and stores its identity, certificate, and credential hashes in `/data`. It has no Home Assistant API credentials. Supervisor access is used only for the documented app-info and discovery endpoints.

Pairing is disabled by default. Enable `pairing_enabled` for one bounded five-minute setup window. The Engine generates a random temporary administrator code when one is not configured and prints it with the certificate fingerprint to administrator-only app logs. Treat those logs as sensitive while pairing is active; permanent access keys are never logged.
