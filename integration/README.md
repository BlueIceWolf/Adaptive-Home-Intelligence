# Core

The canonical integration source is `custom_components/adaptive_home_intelligence`. It provides manual, Supervisor and Zeroconf setup, explicit certificate pin verification, durable pairing/recovery, status entities and sanitized diagnostics. Permanent keys and pending transactions live in a private atomic journal under HA `.storage`; config entries hold metadata and installation identity. No model or device-control path is present.

The manual versioned ZIP extracts into `/config`. The separate flat HACS ZIP is a release asset installed into the domain folder by HACS; root repository manifests provide discovery metadata, not duplicate Python source. Both install paths, real UI flows and lifecycle behavior require owner acceptance. See [installation](../docs/installation.md).
