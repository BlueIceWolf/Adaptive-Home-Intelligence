# Adaptive Home Intelligence

Adaptive Home Intelligence (AHI) is a planned Home Assistant custom integration for learning household patterns, interpreting device states and coordinating bounded, explainable actions.

**Status: alpha hardening.** The Engine HTTPS service, staged pairing and Core integration foundation are implemented. Automated HA Core and HTTPS tests are being added; HA OS installation remains to be verified in a real environment. The development branch is not merged into `main`, and its container image is not published.

## Principles

- Local-first, provider-neutral and optional cloud connectivity.
- Compatible with ordinary Home Assistant installations, regardless of device manufacturer or household size.
- Read-only by default; autonomous actions require explicit authorization.
- Existing automations and equipment safety controls remain independent.
- No mandatory external database, Node-RED, paid service or custom dashboard.

## Development

See [development rules](AGENTS.md), [contribution guide](CONTRIBUTING.md), [architecture](docs/architecture.md), [roadmap](docs/roadmap.md) and [security policy](SECURITY.md).

English is the primary project language; the current interface strings are translated into English and German.

AHI is an independent community project and is not affiliated with Home Assistant or the Open Home Foundation.

## Components

AHI consists of Core (a native Home Assistant integration) and Engine (a Home Assistant app or standalone container), maintained in this same repository. Core provides the secure connection to HA; Engine handles intelligent processing. See [architecture](docs/architecture.md) and [protocol security](docs/protocol-security.md). The software is free to use under the [AHI Software License](LICENSE), not an unrestricted open-source license.

## Setup

The administrator confirms the discovered Engine using its SHA-256 certificate fingerprint and short-lived pairing code. Core then generates and enrolls a unique permanent credential automatically. No permanent token is manually copied. The current development branch and image are not yet available through the normal HA OS app store; see [installation status](docs/installation.md).

See [docs/installation.md](docs/installation.md) for the first alpha test.
