# Adaptive Home Intelligence

Adaptive Home Intelligence (AHI) is a planned Home Assistant custom integration for learning household patterns, interpreting device states and coordinating bounded, explainable actions.

**Status: experimental Core 0.1.0-alpha.4 / Engine 0.1.0-alpha.2.** Core and Engine provide HTTPS status observation and durable, resumable pairing. Core adds opt-in guided power/energy sensor selection, user-confirmed meanings, local validity monitoring and an on-demand reading/check report, an admin live dashboard and per-meter opt-in local daily comparisons. No AI provider, resident learning, device control or automation changes are implemented. Practical HA OS/HACS and hardware acceptance remains with the project owner. [Install (English)](docs/installation.md) · [Installieren (Deutsch)](docs/installation-de.md) · [Prerelease](https://github.com/BlueIceWolf/Adaptive-Home-Intelligence/releases/tag/v0.1.0-alpha.4).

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

AHI consists of Core (a native Home Assistant integration) and Engine (a Home Assistant app or standalone container), maintained in this same repository. Core provides the secure HA connection and status entities; Engine provides the local HTTPS service. Intelligent processing is future work. See [architecture](docs/architecture.md) and [protocol security](docs/protocol-security.md). The software is free to use under the [AHI Software License](LICENSE), not an unrestricted open-source license.

## Setup

The administrator confirms the discovered Engine using its SHA-256 certificate fingerprint and a short-lived code entered through the protected App configuration field. Core then generates and enrolls a unique permanent credential automatically. No permanent token is manually copied. Use the versioned experimental image and release packages described in the [installation instructions](docs/installation.md).

See [docs/installation.md](docs/installation.md) for the first alpha test.
