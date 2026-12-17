# Adaptive Home Intelligence

Adaptive Home Intelligence (AHI) is a planned Home Assistant custom integration for learning household patterns, interpreting device states and coordinating bounded, explainable actions.

**Status: first-live-test preparation.** Version `0.1.0-alpha.1` provides HTTPS status observation and durable, resumable pairing. It does not implement AI providers, resident learning, device control or automation changes. Native Windows network/storage regressions run locally; the owner performs practical HA UI/App acceptance after an approved successful manual build. See [current readiness](docs/alpha-readiness.md) and [the live checklist](docs/live-test.md). No merge, Actions run or publication is performed automatically.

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

The administrator confirms the discovered Engine using its SHA-256 certificate fingerprint and a short-lived code entered through the protected App configuration field. Core then generates and enrolls a unique permanent credential automatically. No permanent token is manually copied. The current development branch and image are not yet available through the normal HA OS app store; see [installation status](docs/installation.md).

See [docs/installation.md](docs/installation.md) for the first alpha test.
