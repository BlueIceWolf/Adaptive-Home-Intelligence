# Adaptive Home Intelligence

Adaptive Home Intelligence (AHI) is a planned Home Assistant custom integration for learning household patterns, interpreting device states and coordinating bounded, explainable actions.

**Status: alpha hardening.** The Engine HTTPS service, persistent pairing and Core integration foundation are implemented. HA OS installation and end-to-end pairing remain to be verified in a real environment.

## Principles

- Local-first, provider-neutral and optional cloud connectivity.
- Compatible with ordinary Home Assistant installations, regardless of device manufacturer or household size.
- Read-only by default; autonomous actions require explicit authorization.
- Existing automations and equipment safety controls remain independent.
- No mandatory external database, Node-RED, paid service or custom dashboard.

## Development

See [development rules](AGENTS.md), [contribution guide](CONTRIBUTING.md), [architecture](docs/architecture.md), [roadmap](docs/roadmap.md) and [security policy](SECURITY.md).

English is the primary project language. German and English interface translations are planned from the first functional release.

AHI is an independent community project and is not affiliated with Home Assistant or the Open Home Foundation.

## Components

AHI consists of Core (a native Home Assistant integration) and Engine (a Home Assistant app or standalone container), maintained in this same repository. Core provides the secure connection to HA; Engine handles intelligent processing. See [architecture](docs/architecture.md) and [protocol security](docs/protocol-security.md). The software is free to use under the [AHI Software License](LICENSE), not an unrestricted open-source license.

## Setup goal

Install and start Engine, add Core in Home Assistant, then confirm the discovered instance. Core generates and enrolls a unique connection credential automatically after secure identity verification. No manual permanent token configuration is required. A secure manual bootstrap fallback is provided when the platform cannot authenticate discovery automatically.

See [docs/installation.md](docs/installation.md) for the first alpha test.
