# Engine app

AHI Engine is packaged as a Home Assistant app and as a standalone container from the same `engine/` implementation.

The app exposes HTTPS only on port `8443` and stores certificates and pairing credentials in `/data`. It does not receive Home Assistant or Supervisor credentials.

Pairing is disabled by default. Enable `pairing_enabled` for one bounded setup window, restart the app, perform the pairing, and disable it again.
