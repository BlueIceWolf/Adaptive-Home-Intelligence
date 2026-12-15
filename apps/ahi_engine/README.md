# Engine app

AHI Engine is packaged as a Home Assistant app and as a standalone container from the same `engine/` implementation.

The app exposes HTTPS only on port `8443` and stores certificates and pairing credentials in `/data`. It does not receive Home Assistant or Supervisor credentials.

Pairing is disabled by default. Set `pairing_code` and enable `pairing_enabled` for one bounded five-minute setup window. The app does not expose the pairing code through discovery or logs. Disable pairing and clear the code after setup.
